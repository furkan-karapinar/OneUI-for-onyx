"""Prepare an NFC startup experiment without disabling the boot rollback."""
import argparse
import hashlib
import struct
import zipfile
import zlib
from pathlib import Path

from dextool import open_jar, find_method


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be a new path")
    owner = "Lcom/android/server/pm/parsing/PackageInfoUtils;"
    jar = open_jar(args.base)
    hits = find_method(jar, owner, "isXmosNfcPackage(Ljava/lang/String;)Z")
    if len(hits) != 1:
        parser.error("expected one existing NFC startup override")
    name, sub, dex, _, offset = hits[0]
    code = dex.code(offset)
    ops = list(dex.insns(offset))
    if (sub != 0 or dex.ver != "039" or code["tries"] or code["regs"] != 3
            or code["ins"] != 1 or not 2 <= code["n"] <= 40
            or not all(any(needle in dex.fmt(pc, op, words)
                           for pc, op, words in ops)
                       for needle in ("'com.android.nfc'", "'com.samsung.android.nfc'"))):
        parser.error("NFC override layout differs from the tested base")
    # False makes both callers preserve the original persistent behavior.
    # Leave offsets, method IDs and every other code item intact.
    with zipfile.ZipFile(args.base) as source:
        data = bytearray(source.read(name))
        start = code["insns"]
        struct.pack_into("<I", data, offset + 8, 0)  # debug data for the old body
        struct.pack_into("<" + "H" * code["n"], data, start,
                         0x0012, *[0] * (code["n"] - 2), 0x000f)
        data[12:32] = hashlib.sha1(data[32:]).digest()
        struct.pack_into("<I", data, 8, zlib.adler32(data[12:]))
        with zipfile.ZipFile(args.output, "x") as result:
            for item in source.infolist():
                result.writestr(item, data if item.filename == name else source.read(item))
    print(f"{name}: disabled the NFC startup override in {args.output}")


if __name__ == "__main__":
    main()
