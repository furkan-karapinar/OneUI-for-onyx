#!/usr/bin/env python3
"""Build an unsigned CneApp APK with idempotent network callback teardown."""

import argparse
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile


TRACKER = Path("com/qualcomm/qti/cne/datacall/DataCallAgent$Tracker.smali")
METHOD = re.compile(r"^\.method public destroyNetworkRequest\(\)V\n.*?^\.end method$", re.M | re.S)
UNREGISTER = (
    "    invoke-virtual {v0, v1}, Landroid/net/ConnectivityManager;"
    "->unregisterNetworkCallback(Landroid/net/ConnectivityManager$NetworkCallback;)V"
)
SIGNATURE = re.compile(r"META-INF/(?:MANIFEST\.MF|[^/]+\.(?:SF|RSA|DSA|EC)|SIG-[^/]+)", re.I)


def patch_tracker(source):
    matches = list(METHOD.finditer(source))
    if len(matches) != 1:
        raise ValueError("expected one Tracker.destroyNetworkRequest()V method")
    method = matches[0]
    original = method.group()
    if (original.count(UNREGISTER + "\n") != 1
            or original.count("    return-void\n") != 1
            or ".catch" in original or "    .registers 3\n" not in original):
        raise ValueError("unexpected Tracker.destroyNetworkRequest()V instructions")
    patched = original.replace(
        UNREGISTER + "\n",
        "    :xmos_try_unregister\n"
        + UNREGISTER + "\n"
        "    :xmos_end_unregister\n"
        "    .catch Ljava/lang/IllegalArgumentException; "
        "{:xmos_try_unregister .. :xmos_end_unregister} :xmos_already_unregistered\n",
    ).replace(
        "    return-void\n",
        "    return-void\n\n"
        "    :xmos_already_unregistered\n"
        "    move-exception v0\n"
        "    return-void\n",
    )
    return source[:method.start()] + patched + source[method.end():]


def patch_apk(source, output, smali_dir):
    if source.resolve() == output.resolve():
        raise ValueError("input and output APKs must differ")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="qtidata-", dir=output.parent) as temp:
        work = Path(temp)
        with zipfile.ZipFile(source) as apk:
            dex_files = [n for n in apk.namelist() if re.fullmatch(r"classes(?:\d+)?\.dex", n)]
            descriptor = b"Lcom/qualcomm/qti/cne/datacall/DataCallAgent$Tracker;"
            candidates = [n for n in dex_files if descriptor in apk.read(n)]
            if len(candidates) != 1:
                raise ValueError("expected exactly one DEX containing the Tracker descriptor")
            member = candidates[0]
            original_dex = work / "original.dex"
            original_dex.write_bytes(apk.read(member))
            smali_tree = work / "smali"
            subprocess.run(
                ["java", "-jar", str(smali_dir / "baksmali-2.5.2.jar"), "d", "-a", "29",
                 str(original_dex), "-o", str(smali_tree)], check=True,
            )
            tracker = smali_tree / TRACKER
            tracker.write_text(patch_tracker(tracker.read_text(encoding="utf-8")),
                               encoding="utf-8", newline="\n")
            patched_dex = work / "patched.dex"
            subprocess.run(
                ["java", "-jar", str(smali_dir / "smali-2.5.2.jar"), "a", "-a", "29",
                 str(smali_tree), "-o", str(patched_dex)], check=True,
            )
            if not patched_dex.is_file():
                raise ValueError("smali assembly produced no DEX")
            candidate = work / "unsigned.apk"
            with zipfile.ZipFile(candidate, "w") as result:
                for entry in apk.infolist():
                    if not SIGNATURE.fullmatch(entry.filename):
                        payload = patched_dex.read_bytes() if entry.filename == member else apk.read(entry)
                        result.writestr(entry, payload)
        candidate.replace(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--smali-dir", type=Path, default=Path.home() / "tools" / "smali")
    args = parser.parse_args()
    try:
        patch_apk(args.source, args.output, args.smali_dir)
    except (OSError, ValueError, zipfile.BadZipFile, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"patch_qtidata: {exc}\n")
    print(f"Unsigned APK for analysis: {args.output}")


if __name__ == "__main__":
    main()
