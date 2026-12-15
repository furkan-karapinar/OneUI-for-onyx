#!/usr/bin/env python3
"""Patch One UI 8 (S911BXXS9EZCI) services.jar so system_server runs on a
non-Samsung (HyperOS) vendor inside the xmos container.

  python -P -E patch_services.py STOCK_services.jar WORKDIR OUT_services_patched.jar
  python -P -E patch_services.py --skip 6,7,9,10,13 STOCK_services.jar WORKDIR OUT_services_patched.jar
  XMOS_SKIP accepts the same list and is combined with --skip.
  python -P -E patch_services.py --lmkd-only BASE_services.jar WORKDIR OUT_services_patched.jar

services.jar holds one dex 041 container with two sub-dexes. baksmali only
reads the first, so each sub-dex is carved into a standalone file first
(041 offsets are absolute from the container start, so the container bytes
with that sub-dex's header copied to offset 0 form a valid dex).

Fixes (see Nekover2/OneUI8-Tablet-GSI BUG-REPORT for 1/3/4/5 on a tablet build):
 1. health: Samsung only reads battery data through vendor.samsung ISehHealth,
    an extension of the AOSP IHealth binder. HyperOS's health HAL has no
    extension, so onRegistration(null, null) dereferences null (crash), and
    BatteryService.mHealthInfo stays null (NPEs everywhere, and an empty
    HealthInfo would read as 0% battery -> low-battery shutdown, which in the
    container powers off the phone). XmosHealthBridge instead polls the AOSP
    IHealth proxy's getHealthInfo() every 3 s and feeds it to BatteryService
    wrapped in a SehHealthInfo, the first time synchronously (onStart waits for it).
 2. onRegistration(old, null) returns instead of crashing (service-callback path).
 3. Samsung waits forever (ServiceManager.waitForService) for its own HALs.
    Every waitForService call goes through XmosSM: a HAL instance name
    ("pkg.IFoo/instance") that the VINTF manifest does not declare is looked up
    once with checkService instead of blocking system_server forever.
 4. SemDisplayQuality service is skipped (blocks on Samsung display HAL).
 5. CameraServiceWorker.onBootPhase runs under try/catch (Samsung-only
    ICameraService transactions fail on the host cameraserver).
 7. The guest never opens Weaver (getWeaverServiceInternal returns null).
 6. A refused initKeystoreSuperKeys (host keystore2 already holds user 0's
    super keys) logs instead of killing system_server.
18. RecentTasks: with no Knox ApplicationPolicyInternal (never published in
    the port), "Close all" in Recents crashed SystemUI on the null. Without a
    policy service there is no policy, so the task is removed as normal.
19. Use standard LMK_PROCPRIO with the AOSP host and omit the Samsung-only
    lmkd commands 100 through 104.
20. Retry a missing SPQR Binder service every 30 seconds in the guest.
21. Treat the two packages in the guest's shared NFC process as non-persistent.
22. If native strategy enumeration is unavailable, allow an explicit host
    communication strategy ID for the guest audio broker.
"""
import argparse
import os, re, shutil, struct, subprocess, sys, zipfile, glob, tempfile
from pathlib import Path

SMALI_DIR = os.environ.get("SMALI_DIR", os.path.join(os.path.expanduser("~"), "tools", "smali"))
BAKSMALI = os.path.join(SMALI_DIR, "baksmali-2.5.2.jar")
SMALI = os.path.join(SMALI_DIR, "smali-2.5.2.jar")
API = "29"

def run(*a):
    print("+", " ".join(a[3:5]) if len(a) > 4 else a)
    subprocess.run(a, check=True)

def carve(dex, work):
    d = bytes(dex); offs = [0]
    while d[offs[-1]+4:offs[-1]+7] == b"041":
        o = offs[-1] + struct.unpack_from("<I", d, offs[-1] + 32)[0]
        if o >= len(d): break
        offs.append(o)
    out = []
    for k, h in enumerate(offs):
        b = bytearray(d); b[0:0x78] = d[h:h+0x78]
        b[4:8] = b"039\0"; struct.pack_into("<I", b, 32, len(b))
        p = os.path.join(work, "sub%d.dex" % k); open(p, "wb").write(b); out.append(p)
    return out

def edit(path, old, new, count=1):
    s = open(path, encoding="utf-8").read()
    n = s.count(old)
    if n != count:
        sys.exit("FATAL: %s: expected %d match(es), found %d:\n%s" % (path, count, n, old))
    open(path, "w", encoding="utf-8", newline="\n").write(s.replace(old, new))

def find(dirs, rel):
    for d in dirs:
        p = os.path.join(d, rel)
        if os.path.exists(p): return p
    sys.exit("FATAL: %s not found" % rel)


def patch_lmkd(path):
    path = Path(path)
    source = path.read_text(encoding="utf-8")
    method = re.compile(r"^\.method public static setOomAdj\(IIII\)V\n.*?^\.end method$", re.M | re.S)
    matches = list(method.finditer(source))
    if len(matches) != 1:
        sys.exit("FATAL: expected one ProcessList.setOomAdj(IIII)V")
    match = matches[0]
    original = match.group()
    branch = re.compile(
        r"    sget-boolean v2, Lcom/android/server/am/DynamicHiddenApp;->LMK_ENABLE_USERSPACE_LMK:Z\n"
        r".*?^    :cond_30\n", re.M | re.S,
    )
    vendor_path = branch.search(original)
    if (not vendor_path or "const/16 v4, 0x65\n" not in vendor_path.group()
            or "    const/4 v2, 0x1\n" not in original[vendor_path.end():]):
        sys.exit("FATAL: unexpected lmkd priority packet setup")
    patched = branch.sub("    const/4 v3, 0x0\n", original, count=1)
    source = source[:match.start()] + patched + source[match.end():]

    header = (".method public static writeLmkd(Ljava/nio/ByteBuffer;Ljava/nio/ByteBuffer;)Z\n"
              "    .registers 9\n")
    if source.count(header) != 1:
        sys.exit("FATAL: unexpected ProcessList.writeLmkd header")
    guard = """
    invoke-virtual {p0}, Ljava/nio/ByteBuffer;->position()I
    move-result v0
    const/4 v1, 0x4
    if-lt v0, v1, :xmos_send_lmkd

    const/4 v0, 0x0
    invoke-virtual {p0, v0}, Ljava/nio/ByteBuffer;->getInt(I)I
    move-result v0
    const/16 v1, 0x64
    if-lt v0, v1, :xmos_send_lmkd
    const/16 v1, 0x68
    if-gt v0, v1, :xmos_send_lmkd
    const/4 v0, 0x0
    return v0

    :xmos_send_lmkd
"""
    path.write_text(source.replace(header, header + guard), encoding="utf-8", newline="\n")


def patch_nfc_persistence(dirs):
    package_info = find(dirs, "com/android/server/pm/parsing/PackageInfoUtils.smali")
    computer = find(dirs, "com/android/server/pm/ComputerEngine.smali")
    package_type = "Lcom/android/server/pm/pkg/AndroidPackage;"
    helper = (
        "Lcom/android/server/pm/parsing/PackageInfoUtils;"
        f"->isPersistentForXmos({package_type})Z"
    )
    edit(computer,
         f"    invoke-interface {{v3}}, {package_type}->isPersistent()Z\n",
         f"    invoke-static {{v3}}, {helper}\n")
    update = (
        "    invoke-static {p1, p2, v1, p3}, Lcom/android/server/pm/parsing/PackageInfoUtils;"
        "->updateApplicationInfo(JLandroid/content/pm/ApplicationInfo;"
        "Lcom/android/server/pm/pkg/PackageUserStateInternal;)V\n"
    )
    edit(package_info, update,
         "    invoke-static {v1}, Lcom/android/server/pm/parsing/PackageInfoUtils;"
         "->clearNfcProcessPersistence(Landroid/content/pm/ApplicationInfo;)V\n\n" + update)

    # Both APKs use android.uid.nfc and start com.android.nfc. Keep their
    # installed packages and signatures intact while suppressing persistence.
    with open(package_info, "a", encoding="utf-8", newline="\n") as stream:
        stream.write(f"""
.method public static isPersistentForXmos({package_type})Z
    .registers 2

    invoke-interface {{p0}}, {package_type}->getPackageName()Ljava/lang/String;
    move-result-object v0
    invoke-static {{v0}}, Lcom/android/server/pm/parsing/PackageInfoUtils;->isXmosNfcPackage(Ljava/lang/String;)Z
    move-result v0
    if-nez v0, :non_persistent

    invoke-interface {{p0}}, {package_type}->isPersistent()Z
    move-result v0
    return v0

    :non_persistent
    const/4 v0, 0x0
    return v0
.end method

.method private static isXmosNfcPackage(Ljava/lang/String;)Z
    .registers 3

    const-string v1, "com.android.nfc"
    invoke-virtual {{v1, p0}}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v0
    if-nez v0, :done

    const-string v1, "com.samsung.android.nfc"
    invoke-virtual {{v1, p0}}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v0
    :done
    return v0
.end method

.method private static clearNfcProcessPersistence(Landroid/content/pm/ApplicationInfo;)V
    .registers 2

    iget-object v0, p0, Landroid/content/pm/ApplicationInfo;->packageName:Ljava/lang/String;
    invoke-static {{v0}}, Lcom/android/server/pm/parsing/PackageInfoUtils;->isXmosNfcPackage(Ljava/lang/String;)Z
    move-result v0
    if-eqz v0, :done

    iget v0, p0, Landroid/content/pm/ApplicationInfo;->flags:I
    and-int/lit8 v0, v0, -0x9
    iput v0, p0, Landroid/content/pm/ApplicationInfo;->flags:I
    :done
    return-void
.end method
""")


def patch_call_strategy(dirs):
    broker = Path(find(dirs, "com/android/server/audio/AudioDeviceBroker.smali"))
    source = broker.read_text(encoding="utf-8")
    pattern = re.compile(
        r"^\.method public final initRoutingStrategyIds\(\)V\n.*?^\.end method$",
        re.M | re.S,
    )
    methods = list(pattern.finditer(source))
    if len(methods) != 1:
        sys.exit("FATAL: expected one audio broker strategy initializer")
    method = methods[0]
    anchor = "    :cond_3d\n    return-void\n"
    if method.group().count(anchor) != 1:
        sys.exit("FATAL: unexpected audio broker strategy initializer")
    replacement = """    :cond_3d
    iget v2, p0, Lcom/android/server/audio/AudioDeviceBroker;->mCommunicationStrategyId:I
    if-gez v2, :xmos_strategy_done

    const-string v0, "xmos.audio.communication_strategy"
    const/4 v1, -0x1
    invoke-static {v0, v1}, Landroid/os/SystemProperties;->getInt(Ljava/lang/String;I)I
    move-result v2
    if-ltz v2, :xmos_strategy_done

    iput v2, p0, Lcom/android/server/audio/AudioDeviceBroker;->mCommunicationStrategyId:I
    const-string v0, "XmosCallRoute"
    const-string v1, "Using configured host communication strategy"
    invoke-static {v0, v1}, Landroid/util/Slog;->i(Ljava/lang/String;Ljava/lang/String;)I

    :xmos_strategy_done
    return-void
"""
    patched = method.group().replace(anchor, replacement)
    broker.write_text(source[:method.start()] + patched + source[method.end():],
                      encoding="utf-8", newline="\n")


def lmkd_only(base, work, out):
    if Path(base).resolve() == Path(out).resolve():
        sys.exit("FATAL: base and output must differ")
    os.makedirs(work, exist_ok=True)
    with zipfile.ZipFile(base) as archive, tempfile.TemporaryDirectory(dir=work) as tmp:
        tmp = Path(tmp)
        dex = tmp / "base.dex"
        data = archive.read("classes.dex")
        if data[:8] != b"dex\n039\0":
            sys.exit("FATAL: expected an assembled 039 base DEX")
        dex.write_bytes(data)
        tree = tmp / "smali"
        run("java", "-Xmx6g", "-jar", BAKSMALI, "d", "-a", API, str(dex), "-o", str(tree))
        patch_lmkd(find([tree], "com/android/server/am/ProcessList.smali"))
        updated = tmp / "updated.dex"
        run("java", "-Xmx6g", "-jar", SMALI, "a", "-a", API, str(tree), "-o", str(updated))
        updated_data = updated.read_bytes()
        package = tmp / "services.jar"
        with zipfile.ZipFile(package, "w") as result:
            for entry in archive.infolist():
                payload = updated_data if entry.filename == "classes.dex" else archive.read(entry)
                result.writestr(entry, payload)
        package.replace(out)
    print("wrote", out)

RECEIVER_FLAG_CHECK = "    const-wide/32 v2, 0x99ae1c7\n"


def patch_receiver_flag(path):
    """Samsung's Bluetooth and Telecom register receivers for Samsung actions
    without RECEIVER_EXPORTED/NOT_EXPORTED. One UI exempts them through its own
    protected-broadcast list, which this vendor lacks, so com.android.bluetooth
    crashed in HeadsetService.<init> (2026-12-14). For system uids (<10000) treat
    the compat change as disabled, i.e. the pre-U behaviour. Apps keep the check."""
    t = open(path, encoding="utf-8").read()
    i = t.find(RECEIVER_FLAG_CHECK)
    if i < 0 or t.count(RECEIVER_FLAG_CHECK) != 1:
        sys.exit("FATAL: receiver export compat check: %d matches" % t.count(RECEIVER_FLAG_CHECK))
    if "xmos_receiver_app" in t:
        return
    j = t.index("move-result v2\n", i) + len("move-result v2\n")
    if "isChangeEnabled(JI)Z" not in t[i:j] or "{v2, v3, v5}" not in t[i:j]:
        sys.exit("FATAL: receiver export compat check layout changed")
    t = t[:j] + ("\n    const/16 v3, 0x2710\n    if-ge v5, v3, :xmos_receiver_app\n"
                 "    const/4 v2, 0x0\n    :xmos_receiver_app\n") + t[j:]
    open(path, "w", encoding="utf-8", newline="\n").write(t)
    print("BroadcastController: system uids keep pre-U receiver export behaviour")


def receiver_only(base, work, out):
    """Apply patch_receiver_flag to an already patched services.jar."""
    class_only(base, work, out, "com/android/server/am/BroadcastController.smali", patch_receiver_flag)


def volume_only(base, work, out):
    """Apply patch_music_volume to an already patched services.jar."""
    class_only(base, work, out, "com/android/server/audio/AudioService$VolumeStreamState.smali", patch_music_volume)


MUSIC_FINE_VOLUME = "    if-ne v2, v3, :cond_7b\n"


def patch_music_volume(path):
    """Samsung's AudioService sends STREAM_MUSIC per-device volume only as the
    l_volume_fine_key parameter, which Infinity X's audio policy ignores, so
    media played at index 0 (-inf, 2026-12-14). Always use setStreamVolumeIndex."""
    t = open(path, encoding="utf-8").read()
    if "xmos_music_volume" in t: return
    if t.count(MUSIC_FINE_VOLUME) != 1 or t.count('"l_volume_fine_key;index="') != 1:
        sys.exit("FATAL: music fine volume branch: %d matches" % t.count(MUSIC_FINE_VOLUME))
    t = t.replace(MUSIC_FINE_VOLUME, MUSIC_FINE_VOLUME.replace("if-ne v2, v3, :cond_7b",
                  "goto :cond_7b  # xmos_music_volume"))
    open(path, "w", encoding="utf-8", newline="\n").write(t)
    print("VolumeStreamState: music volume through setStreamVolumeIndex")


BT_SEC_OFFLOAD = "    if-ne v4, v5, :cond_22\n"


def patch_bt_codec(path):
    """BtHelper.getCodec returns Samsung's AUDIO_FORMAT_SEC_BT_A2DP_OFFLOAD
    (0x200000) when Samsung BT offload is on. AOSP AIDL conversion has no such
    format, so AudioSystem.setDeviceConnectionState failed with BAD_VALUE and
    A2DP never became an output (2026-12-14). Always report the real codec."""
    t = open(path, encoding="utf-8").read()
    if "xmos_bt_codec" in t: return
    i = t.find(".method public final declared-synchronized getCodec(")
    j = t.find(".end method", i)
    body = t[i:j]
    if i < 0 or body.count("    const/high16 p2, 0x200000\n") != 1:
        sys.exit("FATAL: BtHelper.getCodec Samsung offload branch layout changed")
    # AUDIO_FORMAT_DEFAULT: APM then routes A2DP to the "bluetooth" HAL module
    # (software encoding), which is the session Samsung's BT stack opens.
    body = body.replace("    const/high16 p2, 0x200000\n", "    const/4 p2, 0x0  # xmos_bt_codec\n")
    open(path, "w", encoding="utf-8", newline="\n").write(t[:i] + body + t[j:])
    print("BtHelper.getCodec: AUDIO_FORMAT_DEFAULT (software A2DP) instead of Samsung offload format")


def btcodec_only(base, work, out):
    class_only(base, work, out, "com/android/server/audio/BtHelper.smali", patch_bt_codec)


def patch_dt2w_wake(path):
    """Samsung PowerManagerService sends every app ACQUIRE_CAUSES_WAKEUP screen
    lock through the edge-lighting check, which wakes the screen ~0.5 s late.
    The onyx double-tap helper (org.xmos.dt2w, tag "xmos:dt2w") must wake at
    once (2026-12-15). Skip the edge-lighting branch for tags "xmos:*"."""
    t = open(path, encoding="utf-8").read()
    if "xmos_dt2w_wake" in t: return
    i = t.find(".method public final applyWakeLockFlagsOnAcquireLocked(")
    j = t.find(".end method", i)
    body = t[i:j]
    a = "    :cond_b1\n"
    if i < 0 or body.count(a) != 1 or "isWakeUpPreventionNeededForEdgeLightingLocked" not in body:
        sys.exit("FATAL: applyWakeLockFlagsOnAcquireLocked layout changed")
    hook = (a + "    iget-object v0, v11, Lcom/android/server/power/PowerManagerService$WakeLock;->mTag:Ljava/lang/String;  # xmos_dt2w_wake\n"
            "    if-eqz v0, :xmos_dt2w_go\n"
            "    const-string v2, \"xmos:\"\n"
            "    invoke-virtual {v0, v2}, Ljava/lang/String;->startsWith(Ljava/lang/String;)Z\n"
            "    move-result v0\n"
            "    if-nez v0, :cond_af\n"
            "    :xmos_dt2w_go\n")
    body = body.replace(a, hook)
    open(path, "w", encoding="utf-8", newline="\n").write(t[:i] + body + t[j:])
    print("PowerManagerService: xmos:* wake locks wake at once (no edge-lighting delay)")


def dt2w_only(base, work, out):
    class_only(base, work, out, "com/android/server/power/PowerManagerService.smali", patch_dt2w_wake)


def patch_active_stream(path):
    """Use Android stream activity when the Samsung policy parameter is unavailable."""
    file = Path(path)
    source = file.read_text(encoding="utf-8")
    method = r"(?ms)(^\.method public static getActiveStreamTypeInternal\(IZ\)I\n)(.*?)(^\.end method$)"
    match = re.search(method, source)
    if not match or "->getActiveStreamMaskFallback()I" in source:
        raise ValueError("Unexpected or already patched AudioStreamUtils")
    body = match[2]
    parse = "    invoke-static {v0}, Ljava/lang/Integer;->parseInt(Ljava/lang/String;)I"
    if body.count(parse) != 1 or '"l_stream_active"' not in body:
        raise ValueError("Unexpected active stream parsing code")
    body = body.replace(
        parse,
        "    if-eqz v0, :xmos_active_stream_fallback\n"
        "    invoke-virtual {v0}, Ljava/lang/String;->isEmpty()Z\n"
        "    move-result v1\n"
        "    if-nez v1, :xmos_active_stream_fallback\n\n" + parse,
    )
    # Keep the old branch destination and replace its -1 mask.
    # Every bit in -1 is set, so it incorrectly selected accessibility.
    handler = (
        r"(?ms)(^\s*\.catch Ljava/lang/NumberFormatException; "
        r"\{:[\w]+ \.\. :[\w]+\} :([\w]+)\n)"
        r".*?^    goto :([\w]+)\n.*?^    :\2\n.*?^    const/4 v0, -0x1\s*\n"
    )
    body, count = re.subn(
        handler,
        lambda m: m[1] + "\n    goto :" + m[3] + "\n\n    :" + m[2] +
        "\n    move-exception v0\n\n    :xmos_active_stream_fallback\n"
        "    invoke-static {}, Lcom/samsung/android/server/audio/utils/AudioStreamUtils;->getActiveStreamMaskFallback()I\n"
        "    move-result v0\n\n",
        body,
    )
    if count != 1 or len(re.findall(r"(?m)^    :xmos_active_stream_fallback\n", body)) != 1:
        raise ValueError("Unexpected active stream exception handler")
    # Samsung's existing selector consumes these bits in a fixed priority order.
    lines = [
        "\n\n.method private static getActiveStreamMaskFallback()I",
        "    .registers 4",
        "    const/4 v0, 0x0",
        "    const/4 v1, 0x0",
    ]
    for stream, mask in ((10, 0x400), (0, 0x1), (3, 0x8), (4, 0x10),
                         (5, 0x20), (11, 0x800), (2, 0x4)):
        lines.extend([
            f"    const/16 v2, {stream:#x}",
            "    invoke-static {v2, v1}, Landroid/media/AudioSystem;->isStreamActive(II)Z",
            "    move-result v3",
            f"    if-eqz v3, :stream_{stream}",
            f"    or-int/lit16 v0, v0, {mask:#x}",
            f"    :stream_{stream}",
        ])
    lines.extend(["    return v0", ".end method"])
    updated = source[:match.start(2)] + body + match[3] + "\n".join(lines) + source[match.end():]
    file.write_text(updated, encoding="utf-8", newline="\n")


def active_stream_only(base, work, out):
    class_only(base, work, out,
               "com/samsung/android/server/audio/utils/AudioStreamUtils.smali", patch_active_stream)


def class_only(base, work, out, rel, patch):
    if Path(base).resolve() == Path(out).resolve():
        sys.exit("FATAL: base and output must differ")
    os.makedirs(work, exist_ok=True)
    cls = ("L" + rel[:-len(".smali")] + ";").encode()
    with zipfile.ZipFile(base) as archive, tempfile.TemporaryDirectory(dir=work) as tmp:
        tmp = Path(tmp)
        hit = None
        for name in sorted(n for n in archive.namelist() if re.fullmatch(r"classes\d*\.dex", n)):
            data = archive.read(name)
            if cls not in data: continue
            dex = tmp / name; dex.write_bytes(data)
            tree = tmp / ("smali_" + name)
            run("java", "-Xmx6g", "-jar", BAKSMALI, "d", "-a", API, str(dex), "-o", str(tree))
            if (tree / rel).is_file():
                hit = (name, tree); break
        if not hit: sys.exit("FATAL: %s not found in %s" % (rel, base))
        name, tree = hit
        patch(str(tree / rel))
        updated = tmp / "updated.dex"
        run("java", "-Xmx6g", "-jar", SMALI, "a", "-a", API, str(tree), "-o", str(updated))
        package = tmp / "services.jar"
        with zipfile.ZipFile(package, "w") as result:
            for entry in archive.infolist():
                if entry.filename == name:
                    result.write(updated, name, compress_type=zipfile.ZIP_STORED)
                else:
                    result.writestr(entry, archive.read(entry))
        shutil.copyfile(package, out)
    print("wrote", out)


PERMCTL = r'''.class public final Lcom/android/server/audio/XmosPermCtl;
.super Ljava/lang/Object;

.method public static get(Landroid/media/IAudioPolicyService;)Lcom/android/media/permission/INativePermissionController;
    .registers 6
    invoke-static {}, Landroid/os/Parcel;->obtain()Landroid/os/Parcel;
    move-result-object v0
    invoke-static {}, Landroid/os/Parcel;->obtain()Landroid/os/Parcel;
    move-result-object v1
    :try_start
    const-string v2, "android.media.IAudioPolicyService"
    invoke-virtual {v0, v2}, Landroid/os/Parcel;->writeInterfaceToken(Ljava/lang/String;)V
    invoke-interface {p0}, Landroid/media/IAudioPolicyService;->asBinder()Landroid/os/IBinder;
    move-result-object v2
    const/16 v3, 0x71
    const/4 v4, 0x0
    invoke-interface {v2, v3, v0, v1, v4}, Landroid/os/IBinder;->transact(ILandroid/os/Parcel;Landroid/os/Parcel;I)Z
    invoke-virtual {v1}, Landroid/os/Parcel;->readException()V
    invoke-virtual {v1}, Landroid/os/Parcel;->readStrongBinder()Landroid/os/IBinder;
    move-result-object v2
    invoke-static {v2}, Lcom/android/media/permission/INativePermissionController$Stub;->asInterface(Landroid/os/IBinder;)Lcom/android/media/permission/INativePermissionController;
    move-result-object v2
    :try_end
    .catchall {:try_start .. :try_end} :catch
    invoke-virtual {v1}, Landroid/os/Parcel;->recycle()V
    invoke-virtual {v0}, Landroid/os/Parcel;->recycle()V
    return-object v2
    :catch
    move-exception v2
    invoke-virtual {v1}, Landroid/os/Parcel;->recycle()V
    invoke-virtual {v0}, Landroid/os/Parcel;->recycle()V
    throw v2
.end method
'''

HEALTH_BRIDGE = r'''.class public final Lcom/android/server/health/XmosHealthBridge;
.super Ljava/lang/Thread;
# xmos: battery data from the AOSP health HAL when there is no ISehHealth.

.field private static sStarted:Z
.field private final mHal:Landroid/hardware/health/IHealth$Stub$Proxy;
.field private final mCb:Lcom/android/server/BatteryService$$ExternalSyntheticLambda14;

.method private constructor <init>(Landroid/hardware/health/IHealth$Stub$Proxy;Lcom/android/server/BatteryService$$ExternalSyntheticLambda14;)V
    .registers 4
    const-string v0, "XmosHealthBridge"
    invoke-direct {p0, v0}, Ljava/lang/Thread;-><init>(Ljava/lang/String;)V
    iput-object p1, p0, Lcom/android/server/health/XmosHealthBridge;->mHal:Landroid/hardware/health/IHealth$Stub$Proxy;
    iput-object p2, p0, Lcom/android/server/health/XmosHealthBridge;->mCb:Lcom/android/server/BatteryService$$ExternalSyntheticLambda14;
    const/4 v0, 0x1
    invoke-virtual {p0, v0}, Ljava/lang/Thread;->setDaemon(Z)V
    return-void
.end method

# In place of reg.onRegistration(null, seh) in HealthServiceWrapperAidl.<init>.
.method public static onRegistration(Lcom/android/server/health/HealthRegCallbackAidl;Landroid/hardware/health/IHealth;Lvendor/samsung/hardware/health/ISehHealth;)V
    .registers 6
    if-eqz p2, :no_seh
    const/4 v0, 0x0
    invoke-virtual {p0, v0, p2}, Lcom/android/server/health/HealthRegCallbackAidl;->onRegistration(Lvendor/samsung/hardware/health/ISehHealth;Lvendor/samsung/hardware/health/ISehHealth;)V
    return-void
    :no_seh
    if-eqz p0, :done
    instance-of v0, p1, Landroid/hardware/health/IHealth$Stub$Proxy;
    if-eqz v0, :no_proxy
    sget-boolean v0, Lcom/android/server/health/XmosHealthBridge;->sStarted:Z
    if-nez v0, :done
    iget-object v0, p0, Lcom/android/server/health/HealthRegCallbackAidl;->mServiceInfoCallback:Lcom/android/server/BatteryService$$ExternalSyntheticLambda14;
    if-eqz v0, :done
    const/4 v1, 0x1
    sput-boolean v1, Lcom/android/server/health/XmosHealthBridge;->sStarted:Z
    check-cast p1, Landroid/hardware/health/IHealth$Stub$Proxy;
    new-instance v1, Lcom/android/server/health/XmosHealthBridge;
    invoke-direct {v1, p1, v0}, Lcom/android/server/health/XmosHealthBridge;-><init>(Landroid/hardware/health/IHealth$Stub$Proxy;Lcom/android/server/BatteryService$$ExternalSyntheticLambda14;)V
    const-string v0, "XmosHealthBridge"
    const-string v2, "no ISehHealth extension: feeding BatteryService from the AOSP health HAL"
    invoke-static {v0, v2}, Landroid/util/Slog;->i(Ljava/lang/String;Ljava/lang/String;)I
    invoke-direct {v1}, Lcom/android/server/health/XmosHealthBridge;->poll()V
    invoke-virtual {v1}, Ljava/lang/Thread;->start()V
    :done
    return-void
    :no_proxy
    const-string v0, "XmosHealthBridge"
    const-string v2, "AOSP health HAL is not a remote proxy; no battery data"
    invoke-static {v0, v2}, Landroid/util/Slog;->e(Ljava/lang/String;Ljava/lang/String;)I
    return-void
.end method

.method private poll()V
    .registers 4
    :try_start
    iget-object v0, p0, Lcom/android/server/health/XmosHealthBridge;->mHal:Landroid/hardware/health/IHealth$Stub$Proxy;
    invoke-virtual {v0}, Landroid/hardware/health/IHealth$Stub$Proxy;->getHealthInfo()Landroid/hardware/health/HealthInfo;
    move-result-object v0
    if-eqz v0, :try_end
    new-instance v1, Lvendor/samsung/hardware/health/SehHealthInfo;
    invoke-direct {v1}, Lvendor/samsung/hardware/health/SehHealthInfo;-><init>()V
    iput-object v0, v1, Lvendor/samsung/hardware/health/SehHealthInfo;->aospHealthInfo:Landroid/hardware/health/HealthInfo;
    iget-object v2, p0, Lcom/android/server/health/XmosHealthBridge;->mCb:Lcom/android/server/BatteryService$$ExternalSyntheticLambda14;
    invoke-virtual {v2, v1}, Lcom/android/server/BatteryService$$ExternalSyntheticLambda14;->update(Lvendor/samsung/hardware/health/SehHealthInfo;)V
    :try_end
    .catch Ljava/lang/Throwable; {:try_start .. :try_end} :err
    return-void
    :err
    move-exception v0
    const-string v1, "XmosHealthBridge"
    const-string v2, "health poll failed"
    invoke-static {v1, v2, v0}, Landroid/util/Slog;->w(Ljava/lang/String;Ljava/lang/String;Ljava/lang/Throwable;)I
    return-void
.end method

.method public run()V
    .registers 3
    :loop
    const-wide/16 v0, 0xbb8
    :try_start
    invoke-static {v0, v1}, Ljava/lang/Thread;->sleep(J)V
    :try_end
    .catch Ljava/lang/InterruptedException; {:try_start .. :try_end} :loop
    invoke-direct {p0}, Lcom/android/server/health/XmosHealthBridge;->poll()V
    goto :loop
.end method
'''

SM_BRIDGE = r'''.class public final Lcom/android/server/XmosSM;
.super Ljava/lang/Object;
# xmos: never block system_server on a HAL the (host) VINTF manifest lacks.

.method public static waitForService(Ljava/lang/String;)Landroid/os/IBinder;
    .registers 3
    if-eqz p0, :wait
    const/16 v0, 0x2f
    invoke-virtual {p0, v0}, Ljava/lang/String;->indexOf(I)I
    move-result v0
    if-ltz v0, :wait
    invoke-static {p0}, Landroid/os/ServiceManager;->isDeclared(Ljava/lang/String;)Z
    move-result v0
    if-nez v0, :wait
    const-string v0, "XmosSM"
    const-string v1, "not waiting for undeclared HAL "
    invoke-virtual {v1, p0}, Ljava/lang/String;->concat(Ljava/lang/String;)Ljava/lang/String;
    move-result-object v1
    invoke-static {v0, v1}, Landroid/util/Slog;->w(Ljava/lang/String;Ljava/lang/String;)I
    invoke-static {p0}, Landroid/os/ServiceManager;->checkService(Ljava/lang/String;)Landroid/os/IBinder;
    move-result-object v0
    return-object v0
    :wait
    invoke-static {p0}, Landroid/os/ServiceManager;->waitForService(Ljava/lang/String;)Landroid/os/IBinder;
    move-result-object v0
    return-object v0
.end method
'''

CAMERA_WRAP = r'''
.method public final onBootPhase(I)V
    .registers 5
    :try_start
    invoke-virtual {p0, p1}, Lcom/samsung/android/camera/CameraServiceWorker;->xmosOnBootPhase(I)V
    :try_end
    .catch Ljava/lang/Throwable; {:try_start .. :try_end} :caught
    return-void
    :caught
    move-exception v0
    const-string v1, "XmosCamera"
    const-string v2, "CameraServiceWorker boot phase failed on the host cameraserver; continuing"
    invoke-static {v1, v2, v0}, Landroid/util/Slog;->w(Ljava/lang/String;Ljava/lang/String;Ljava/lang/Throwable;)I
    return-void
.end method
'''

SUPERKEY_WRAP = r'''
.method public initKeystoreSuperKeys(ILcom/android/server/locksettings/SyntheticPasswordManager$SyntheticPassword;Z)V
    .registers 8
    :try_start
    invoke-virtual {p0, p1, p2, p3}, Lcom/android/server/locksettings/LockSettingsService;->xmosInitKeystoreSuperKeys(ILcom/android/server/locksettings/SyntheticPasswordManager$SyntheticPassword;Z)V
    :try_end
    .catch Ljava/lang/IllegalStateException; {:try_start .. :try_end} :caught
    return-void
    :caught
    move-exception v0
    const-string v1, "XmosLock"
    const-string v2, "host keystore2 kept its existing super keys for this user; continuing"
    invoke-static {v1, v2, v0}, Landroid/util/Slog;->w(Ljava/lang/String;Ljava/lang/String;Ljava/lang/Throwable;)I
    return-void
.end method
'''

def main(stock, work, out, skip_steps=frozenset()):
    def enabled(step):
        if step in skip_steps:
            print(f"ATLANDI: adım {step}")
            return False
        return True

    os.makedirs(work, exist_ok=True)
    z = zipfile.ZipFile(stock)
    names = [i.filename for i in z.infolist()]
    if names.count("classes.dex") != 1 or any(re.match(r"classes\d+\.dex", n) for n in names):
        sys.exit("FATAL: expected a single classes.dex container in %s" % stock)
    subs = carve(z.read("classes.dex"), work)
    dirs = []
    for k, p in enumerate(subs):
        d = os.path.join(work, "s%d" % k); shutil.rmtree(d, ignore_errors=True)
        run("java", "-Xmx6g", "-jar", BAKSMALI, "d", "-a", API, p, "-o", d)
        dirs.append(d)

    # 1. health bridge hook
    if enabled(1):
        w = find(dirs, "com/android/server/health/HealthServiceWrapperAidl.smali")
        edit(w, "invoke-virtual {p1, v6, v1}, Lcom/android/server/health/HealthRegCallbackAidl;->onRegistration(Lvendor/samsung/hardware/health/ISehHealth;Lvendor/samsung/hardware/health/ISehHealth;)V",
                "invoke-static {p1, v7, v1}, Lcom/android/server/health/XmosHealthBridge;->onRegistration(Lcom/android/server/health/HealthRegCallbackAidl;Landroid/hardware/health/IHealth;Lvendor/samsung/hardware/health/ISehHealth;)V")
        open(os.path.join(os.path.dirname(w), "XmosHealthBridge.smali"), "w", newline="\n").write(HEALTH_BRIDGE)

    # 2. onRegistration(old, null): return
    if enabled(2):
        r = find(dirs, "com/android/server/health/HealthRegCallbackAidl.smali")
        s = open(r, encoding="utf-8").read()
        m = re.search(r"(\.method public onRegistration\(Lvendor/samsung/hardware/health/ISehHealth;Lvendor/samsung/hardware/health/ISehHealth;\)V\n(?:.*\n)*?)(    new-instance v0, Ljava/lang/StringBuilder;\n)", s)
        if not m: sys.exit("FATAL: onRegistration entry not found")
        s = s[:m.end(1)] + "    if-nez p2, :xmos_has_new\n    return-void\n    :xmos_has_new\n" + s[m.end(1):]
        open(r, "w", encoding="utf-8", newline="\n").write(s)

    # 3. waitForService -> XmosSM.waitForService everywhere
    if enabled(3):
        old = "Landroid/os/ServiceManager;->waitForService(Ljava/lang/String;)Landroid/os/IBinder;"
        n = 0
        for d in dirs:
            for p in glob.glob(os.path.join(d, "**", "*.smali"), recursive=True):
                s = open(p, encoding="utf-8").read()
                if old in s:
                    n += s.count(old)
                    open(p, "w", encoding="utf-8", newline="\n").write(s.replace(old, "Lcom/android/server/XmosSM;->waitForService(Ljava/lang/String;)Landroid/os/IBinder;"))
        print("waitForService call sites redirected:", n)
        open(os.path.join(dirs[0], "com/android/server/XmosSM.smali"), "w", newline="\n").write(SM_BRIDGE)

    # 4. skip SemDisplayQuality
    if enabled(4):
        ss = find(dirs, "com/android/server/SystemServer.smali")
        s = open(ss, encoding="utf-8").read()
        pat = re.compile(r"(sget-boolean (v\d+), Lcom/samsung/android/displayquality/SemDisplayQualityFeature;->ENABLED:Z\n(?:(?!    if-).*\n){0,12})    if-eqz \2, (:cond_\w+)\n")
        ms = list(pat.finditer(s))
        if len(ms) != 1: sys.exit("FATAL: SemDisplayQuality guard: %d matches" % len(ms))
        m = ms[0]
        s = s[:m.start()] + m.group(1) + "    goto %s\n" % m.group(3) + s[m.end():]
        open(ss, "w", encoding="utf-8", newline="\n").write(s)

    # 5. CameraServiceWorker.onBootPhase: phase 600 registers a CameraManager
    #    availability callback, whose Samsung-only isHiddenIdPermittedPackage
    #    transaction HyperOS's cameraserver does not know -> ParcelFormatException
    #    killed system_server (seventh One UI takeover, 2026-12-12). Run the
    #    original under try/catch so a failing phase only logs.
    if enabled(5):
        cw = find(dirs, "com/samsung/android/camera/CameraServiceWorker.smali")
        edit(cw, ".method public final onBootPhase(I)V\n", ".method public final xmosOnBootPhase(I)V\n")
        open(cw, "a", encoding="utf-8", newline="\n").write(CAMERA_WRAP)

    # 6. LockSettingsService.initKeystoreSuperKeys: the guest shares the host
    #    keystore2, where user 0's super keys already exist (HyperOS's).
    #    keystore2 rightly refuses to re-init them (allow_existing=false) and
    #    the IllegalStateException killed system_server (ninth One UI takeover,
    #    2026-12-12). Keep the request unchanged; only survive the refusal.
    if enabled(6):
        ls = find(dirs, "com/android/server/locksettings/LockSettingsService.smali")
        sig = "initKeystoreSuperKeys(ILcom/android/server/locksettings/SyntheticPasswordManager$SyntheticPassword;Z)V"
        edit(ls, ".method public " + sig + "\n", ".method public xmosInitKeystoreSuperKeys" + sig[len("initKeystoreSuperKeys"):] + "\n")
        open(ls, "a", encoding="utf-8", newline="\n").write(SUPERKEY_WRAP)

    # 7. No Weaver for the guest. HyperOS keeps the user's screen-lock secrets
    #    in the shared Weaver chip; the guest has no screen lock, yet One UI
    #    enrolled its unsecured user into a slot (eleventh takeover; the slot
    #    fence kept it off HyperOS's slots). getWeaverServiceInternal is the
    #    only place services.jar opens Weaver (AIDL, then HIDL): make it report
    #    none, so LockSettings uses AOSP's no-Weaver path and never writes the
    #    chip. The user asked for this on 2026-12-12.
    if enabled(7):
        sp = find(dirs, "com/android/server/locksettings/SyntheticPasswordManager.smali")
        s7 = open(sp, encoding="utf-8").read()
        pat7 = re.compile(r"(\.method public final getWeaverServiceInternal\(\)Landroid/hardware/weaver/IWeaver;\n)(?:.*\n)*?(\.end method\n)")
        m7 = list(pat7.finditer(s7))
        if len(m7) != 1: sys.exit("FATAL: getWeaverServiceInternal: %d matches" % len(m7))
        s7 = s7[:m7[0].start()] + m7[0].group(1) + "    .registers 2\n    const/4 v0, 0x0\n    return-object v0\n" + m7[0].group(2) + s7[m7[0].end():]
        open(sp, "w", encoding="utf-8", newline="\n").write(s7)

    # 8. ActivityManagerService.dumpLmkLocked: skip the lmkd part of dumps. The
    #    guest talks to the host's lmkd, which never answers the request; on an
    #    ANR Samsung's SystemDumpWriter dumps AMS with the AMS lock held, waited
    #    on lmkd forever and the watchdog killed system_server after 68 s
    #    (twenty-first takeover, 2026-12-12). Only diagnostics are lost.
    if enabled(8):
        am = find(dirs, "com/android/server/am/ActivityManagerService.smali")
        s8 = open(am, encoding="utf-8").read()
        pat8 = re.compile(r"(\.method public static dumpLmkLocked\(Ljava/io/PrintWriter;\)V\n)(?:.*\n)*?(\.end method\n)")
        m8 = list(pat8.finditer(s8))
        if len(m8) != 1: sys.exit("FATAL: dumpLmkLocked: %d matches" % len(m8))
        s8 = s8[:m8[0].start()] + m8[0].group(1) + "    .registers 1\n    return-void\n" + m8[0].group(2) + s8[m8[0].end():]
        open(am, "w", encoding="utf-8", newline="\n").write(s8)

    # 9. UsbGadgetAidl.setCurrentUsbFunctions: answer for the HAL, never reset
    #    the gadget. At boot completed One UI's UsbDeviceManager re-applied the
    #    functions through the host's gadget HAL, which re-enumerated USB under
    #    adb; the IPA GSI channels behind it then failed to stop and the whole
    #    phone froze (thirteenth to twentieth takeovers). Stopping the HAL instead
    #    left UsbService waiting at boot completed and the watchdog killed
    #    system_server (twenty-second, 2026-12-12). The host's init keeps owning
    #    the USB configuration; the guest is told every change succeeded.
    if enabled(9):
        ug = find(dirs, "com/android/server/usb/hal/gadget/UsbGadgetAidl.smali")
        hal_call = """    const/16 v1, 0x9c4

    int-to-long v4, v1

    move-wide v1, p2

    move-wide v6, p4

    invoke-interface/range {v0 .. v7}, Landroid/hardware/usb/gadget/IUsbGadget;->setCurrentUsbFunctions(JLandroid/hardware/usb/gadget/IUsbGadgetCallback;JJ)V
"""
        s9 = open(ug, encoding="utf-8").read()
        s9 = __import__("re").sub(r"\n\s*\.line \d+\n", "\n", s9) if hal_call not in s9 else s9
        if s9.count(hal_call) != 1:
            # tolerate .line directives between the instructions
            pat9 = re.compile(r"    const/16 v1, 0x9c4\n(?:.*\n)*?    invoke-interface/range \{v0 \.\. v7\}, Landroid/hardware/usb/gadget/IUsbGadget;->setCurrentUsbFunctions\(JLandroid/hardware/usb/gadget/IUsbGadgetCallback;JJ\)V\n")
            m9 = list(pat9.finditer(s9))
            if len(m9) != 1: sys.exit("FATAL: UsbGadgetAidl.setCurrentUsbFunctions: %d matches" % len(m9))
            span = (m9[0].start(), m9[0].end())
        else:
            i = s9.index(hal_call); span = (i, i + len(hal_call))
        s9 = s9[:span[0]] + """    move-object v0, v3
    move-wide v1, p2
    const/4 v3, 0x0
    move-wide v4, p4
    invoke-virtual/range {v0 .. v5}, Lcom/android/server/usb/hal/gadget/UsbGadgetAidl$UsbGadgetCallback;->setCurrentUsbFunctionsCb(JIJ)V
""" + s9[span[1]:]
        open(ug, "w", encoding="utf-8", newline="\n").write(s9)

    # 10. ActivityManagerService.finishBooting: do not set sys.boot_completed and
    #     dev.bootcomplete. They are the host's properties; host init runs every
    #     "on property:sys.boot_completed=1" action again on each set, even with the
    #     same value (qcom-post-boot, UFS tuning, KernelSU's boot-completed stage),
    #     and the whole phone froze right after (twenty-seventh takeover,
    #     2026-12-12). The guest writes its own names instead; the host's 1 stays.
    if enabled(10):
        s10 = open(am, encoding="utf-8").read()
        for old, new in (('"sys.boot_completed"', '"xmos.guest.boot_completed"'),
                         ('"dev.bootcomplete"', '"xmos.guest.bootcomplete"')):
            pat10 = re.compile(r'(const-string(?:/jumbo)? (v\d+), )' + re.escape(old) +
                               r'(\n(?:\s*\.line \d+\n|\s*\n)*\s*const-string v\d+, "1"\n(?:\s*\.line \d+\n|\s*\n)*\s*invoke-static \{\2, v\d+\}, Landroid/os/SystemProperties;->set\(Ljava/lang/String;Ljava/lang/String;\)V)')
            s10, n10 = pat10.subn(lambda m: m.group(1) + new + m.group(3), s10)
            if n10 != 1: sys.exit("FATAL: AMS set %s: %d matches" % (old, n10))
        open(am, "w", encoding="utf-8", newline="\n").write(s10)

    # 11. UserDataPreparer.destroyUserDataLI: never destroy user data. When
    #     vold's prepareUserStorage failed (Samsung PDP "Can not Set cekeyunlock")
    #     PackageManager destroyed user 0 to start over, and Samsung's vold
    #     triggered a kernel panic through sysrq rather than wipe the CE storage:
    #     the "freezes" of the earlier takeovers (thirty-second, 2026-12-12). The
    #     guest keeps its data and runs on without that user's CE folders.
    if enabled(11):
        udp = find(dirs, "com/android/server/pm/UserDataPreparer.smali")
        s11 = open(udp, encoding="utf-8").read()
        pat11 = re.compile(r"(\.method public final destroyUserDataLI\(IILjava/lang/String;\)V\n)(?:.*\n)*?(\.end method\n)")
        m11 = list(pat11.finditer(s11))
        if len(m11) != 1: sys.exit("FATAL: destroyUserDataLI: %d matches" % len(m11))
        s11 = s11[:m11[0].start()] + m11[0].group(1) + "    .registers 4\n    return-void\n" + m11[0].group(2) + s11[m11[0].end():]
        open(udp, "w", encoding="utf-8", newline="\n").write(s11)

    # 12. UserDataPreparer.prepareUserDataLI: never reboot into recovery to wipe
    #     userdata. With patch 11 the guest, still failing to prepare user 0,
    #     called RecoverySystem.rebootPromptAndWipeUserData: a factory reset of
    #     the phone (it failed, and system_server died on "error rebooting into
    #     recovery"; thirty-third takeover, 2026-12-12). The failure is logged
    #     and the guest boots on.
    if enabled(12):
        wipe = "    invoke-static {v0, v1}, Landroid/os/RecoverySystem;->rebootPromptAndWipeUserData(Landroid/content/Context;Ljava/lang/String;)V\n"
        s12 = open(udp, encoding="utf-8").read()
        if s12.count(wipe) != 1: sys.exit("FATAL: rebootPromptAndWipeUserData: %d matches" % s12.count(wipe))
        open(udp, "w", encoding="utf-8", newline="\n").write(s12.replace(wipe, "    nop\n"))
        for d in dirs:
            for root, _, files in os.walk(d):
                for f in files:
                    if f.endswith(".smali") and "rebootPromptAndWipeUserData(" in open(os.path.join(root, f), encoding="utf-8").read():
                        print("note: rebootPromptAndWipeUserData still called in", os.path.relpath(os.path.join(root, f), d))

    # 13. SyntheticPasswordManager: store the guest's SP protector key without
    #     rollback resistance (the fallback path AOSP already has). The lock guard
    #     restores the host keystore database after every session, so each
    #     session's rollback-resistant key stayed behind in KeyMint's limited
    #     storage; after many sessions the new key came back "permanently
    #     invalidated" and system_server died (eleventh and thirty-sixth
    #     takeovers, 2026-12-12).
    if enabled(13):
        spm = find(dirs, "com/android/server/locksettings/SyntheticPasswordManager.smali")
        rr = "invoke-virtual {v2, p1, v3, p5}, Ljava/security/KeyStore;->setEntry(Ljava/lang/String;Ljava/security/KeyStore$Entry;Ljava/security/KeyStore$ProtectionParameter;)V"
        s13 = open(spm, encoding="utf-8").read()
        if s13.count(rr) != 1: sys.exit("FATAL: SP rollback-resistant setEntry: %d matches" % s13.count(rr))
        open(spm, "w", encoding="utf-8", newline="\n").write(s13.replace(rr, rr.replace("{v2, p1, v3, p5}", "{v2, p1, v3, p4}")))

    # 14. Drop the Samsung dump and reset-reason calls (android.os.Debug.saveDump /
    #     saveResetReason). They start the bugreportm and resetreason init services
    #     through ctl.start, which the guest may not do; the RuntimeException
    #     killed system_server on the first ANR (thirty-seventh takeover).
    if enabled(14):
        import re as _re
        n14 = 0
        for d in dirs:
            for root, _, files in os.walk(d):
                for fn in files:
                    if not fn.endswith(".smali"): continue
                    fp = os.path.join(root, fn)
                    t = open(fp, encoding="utf-8").read()
                    if "Landroid/os/Debug;->save" not in t: continue
                    t2, k = _re.subn(r"invoke-static \{[^}]*\}, Landroid/os/Debug;->(saveDump|saveResetReason)\([^)]*\)V", "nop", t)
                    if k:
                        n14 += k
                        open(fp, "w", encoding="utf-8", newline="\n").write(t2)
        print("Debug.saveDump/saveResetReason calls removed: %d" % n14)
        if n14 == 0: sys.exit("FATAL: no Debug.save calls found")

    # 15. StorageManagerService.setCeStorageProtection: succeed without vold.
    #     The guest's /data is a plain loop image, so its vold has no fscrypt
    #     policy and no CE key; when LockSettings first set up the synthetic
    #     password on a fresh guest data image, vold refused ("Generating storage
    #     key not allowed") and system_server died (Infinity X host, 2026-12-13).
    #     Nothing is encrypted there to protect; the host's lock state is untouched.
    if enabled(15):
        sms = find(dirs, "com/android/server/StorageManagerService.smali")
        s15 = open(sms, encoding="utf-8").read()
        pat15 = re.compile(r"(\.method public (?:final )?setCeStorageProtection\(I\[B\)V\n)(?:.*\n)*?(\.end method\n)")
        m15 = list(pat15.finditer(s15))
        if len(m15) != 1: sys.exit("FATAL: setCeStorageProtection: %d matches" % len(m15))
        s15 = s15[:m15[0].start()] + m15[0].group(1) + "    .registers 3\n    return-void\n" + m15[0].group(2) + s15[m15[0].end():]
        open(sms, "w", encoding="utf-8", newline="\n").write(s15)

    # 16. StorageManagerService.unlockCeStorage: skip vold's unlock, still mark
    #     the user's CE storage unlocked. Same cause as 15: no CE key in the
    #     guest's vold, which refused and killed system_server (2026-12-13).
    if enabled(16):
        sms = find(dirs, "com/android/server/StorageManagerService.smali")
        uce = "    invoke-interface {v0, p1, p2}, Landroid/os/IVold;->unlockCeStorage(I[B)V\n"
        s16 = open(sms, encoding="utf-8").read()
        if s16.count(uce) != 1: sys.exit("FATAL: IVold.unlockCeStorage: %d matches" % s16.count(uce))
        open(sms, "w", encoding="utf-8", newline="\n").write(s16.replace(uce, "    nop\n"))

    # 17. AudioService asks audioserver for its permission controller with
    #     Samsung's transaction code (0x68); Infinity X's audioserver numbers
    #     getPermissionController 0x71, so the guest never pushed its apps'
    #     uids/permissions and every guest AudioRecord was refused with
    #     EX_SECURITY (Samsung Camera died at launch, 2026-12-13). A helper makes
    #     the call with the host's code (XMOS_APS_PERMCTL_CODE in the class).
    if enabled(17):
        lam = find(dirs, "com/android/server/audio/AudioService$$ExternalSyntheticLambda19.smali")
        edit(lam, "    invoke-interface {v1}, Landroid/media/IAudioPolicyService;->getPermissionController()Lcom/android/media/permission/INativePermissionController;\n",
                  "    invoke-static {v1}, Lcom/android/server/audio/XmosPermCtl;->get(Landroid/media/IAudioPolicyService;)Lcom/android/media/permission/INativePermissionController;\n")
        open(os.path.join(os.path.dirname(lam), "XmosPermCtl.smali"), "w", encoding="utf-8", newline="\n").write(PERMCTL)

    # 18. No policy service -> no policy: skip the check and remove the task
    #     (:cond_82 is the "not stop-disabled" path).
    if enabled(18):
        recent = find(dirs, "com/android/server/wm/RecentTasks.smali")
        policy_cast = "    check-cast v5, Lcom/samsung/android/knox/localservice/ApplicationPolicyInternal;\n"
        edit(recent, policy_cast, policy_cast + "\n    if-eqz v5, :cond_82\n")

    # 19. Use the AOSP LMKD protocol.
    if enabled(19):
        patch_lmkd(find(dirs, "com/android/server/am/ProcessList.smali"))

    # 20. Keep the lookup and death recipient. Slow only SpqrService retries.
    if enabled(20):
        profile = find(dirs, "com/android/server/ProfileService.smali")
        retry = (
            "    const-wide/16 v2, 0x3e8\n\n"
            "    .line 78\n    .line 79\n"
            "    invoke-virtual {v0, v1, v2, v3}, Landroid/os/Handler;->postDelayed(Ljava/lang/Runnable;J)Z\n"
        )
        edit(profile, retry,
             "    instance-of v2, p0, Lcom/android/server/SpqrService;\n"
             "    if-eqz v2, :xmos_default_retry_delay\n"
             "    const-wide/16 v2, 0x7530\n"
             "    goto :xmos_post_retry\n\n"
             "    :xmos_default_retry_delay\n"
             + retry.replace("    .line 78", "    :xmos_post_retry\n    .line 78"))

    # 21. Suppress NFC persistence.
    if enabled(21):
        patch_nfc_persistence(dirs)

    # 22. Apply the communication strategy fallback.
    if enabled(22):
        patch_call_strategy(dirs)

    # 23. Receiver export flag: system uids keep the pre-U behaviour.
    if enabled(23):
        patch_receiver_flag(find(dirs, "com/android/server/am/BroadcastController.smali"))

    # 24. STREAM_MUSIC volume through setStreamVolumeIndex, not Samsung fine volume.
    if enabled(24):
        patch_music_volume(find(dirs, "com/android/server/audio/AudioService$VolumeStreamState.smali"))

    # 25. BtHelper.getCodec: real codec, not Samsung's A2DP offload format.
    if enabled(25):
        patch_bt_codec(find(dirs, "com/android/server/audio/BtHelper.smali"))
    # 26. Double-tap helper wake locks skip Samsung's edge-lighting delay.
    if enabled(26):
        patch_dt2w_wake(find(dirs, "com/android/server/power/PowerManagerService.smali"))

    # assemble
    dexes = []
    for k, d in enumerate(dirs):
        o = os.path.join(work, "classes%s.dex" % ("" if k == 0 else k + 1))
        run("java", "-Xmx6g", "-jar", SMALI, "a", "-a", API, d, "-o", o)
        dexes.append(o)
    tmp = out + ".tmp"
    with zipfile.ZipFile(tmp, "w") as zo:
        for i in z.infolist():
            if i.filename == "classes.dex": continue
            zo.writestr(i, z.read(i.filename))
        for o in dexes:
            zo.write(o, os.path.basename(o), compress_type=zipfile.ZIP_STORED)
    os.replace(tmp, out)
    print("wrote", out)

def parse_skip(value):
    steps = set()
    for item in value.split(","):
        item = item.strip()
        if not item.isascii() or not item.isdecimal() or len(item) > 2 or not 1 <= int(item) <= 26:
            raise argparse.ArgumentTypeError(f"geçersiz yama adımı {item!r}; 1–26 bekleniyor")
        steps.add(int(item))
    return steps


if __name__ == "__main__":
    if sys.argv[1:2] == ["--lmkd-only"]:
        lmkd_only(*sys.argv[2:])
    elif sys.argv[1:2] == ["--receiver-only"]:
        receiver_only(*sys.argv[2:])
    elif sys.argv[1:2] == ["--volume-only"]:
        volume_only(*sys.argv[2:])
    elif sys.argv[1:2] == ["--dt2w-only"]:
        dt2w_only(*sys.argv[2:])
    elif sys.argv[1:2] == ["--btcodec-only"]:
        btcodec_only(*sys.argv[2:])
    elif sys.argv[1:2] == ["--active-stream-only"]:
        active_stream_only(*sys.argv[2:])
    else:
        parser = argparse.ArgumentParser(description="Patch One UI services.jar")
        parser.add_argument("--skip", type=parse_skip, default=set(), metavar="N,N,...")
        parser.add_argument("stock")
        parser.add_argument("work")
        parser.add_argument("out")
        args = parser.parse_args()
        env_skip = os.environ.get("XMOS_SKIP", "").strip()
        if env_skip:
            try:
                args.skip.update(parse_skip(env_skip))
            except argparse.ArgumentTypeError as exc:
                parser.error(f"XMOS_SKIP: {exc}")
        main(args.stock, args.work, args.out, args.skip)
