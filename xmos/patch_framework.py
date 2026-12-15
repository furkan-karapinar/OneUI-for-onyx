"""Compatibility patches for One UI's framework.jar on the Xiaomi vendor.

Usage: python -P patch_framework.py <stock framework.jar> <work dir> <out jar>

1. Camera ID map. Samsung's camera app opens Samsung-only device IDs (20 =
   BACK_SEAMLESS_ZOOM, 100 tele, 101 wide, 21..24 dual portrait...) that the
   Xiaomi camera HAL does not have (it lists 0..6), so it died on "unknown device
   20" (forty-first takeover, 2026-12-12). CameraManager now maps such IDs to
   Xiaomi's before asking cameraserver: getCameraCharacteristics(String, int)
   and openCameraDeviceUserAsync, which every public overload goes through.
   The map is built in and can be replaced at run time with the property
   xmos.camera.idmap, e.g. "20:0,101:2" (empty pairs are ignored).
"""
import os, re, struct, sys, zipfile, subprocess, shutil

SMALI_DIR = os.environ.get("SMALI_DIR", os.path.join(os.path.expanduser("~"), "tools", "smali"))
BAKSMALI = os.path.join(SMALI_DIR, "baksmali-2.5.2.jar")
SMALI = os.path.join(SMALI_DIR, "smali-2.5.2.jar")
API = "29"

# Xiaomi onyx: 0 main back (4.94 mm), 1 front, 2 ultra wide back (1.6 mm),
# 3 back aux, 4 logical back (2+0), 5/6 front aux. No telephoto.
DEFAULT_MAP = "20:0,21:0,22:1,23:0,24:0,100:0,101:2,102:0,104:0"

MAP_CLASS = r'''.class public final Landroid/hardware/camera2/XmosCameraIdMap;
.super Ljava/lang/Object;

.method public static map(Ljava/lang/String;)Ljava/lang/String;
    .locals 7
    if-nez p0, :start
    return-object p0
    :start
    const-string v0, "xmos.camera.idmap"
    const-string v1, "%s"
    invoke-static {v0, v1}, Landroid/os/SystemProperties;->get(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v0
    const-string v1, ","
    invoke-virtual {v0, v1}, Ljava/lang/String;->split(Ljava/lang/String;)[Ljava/lang/String;
    move-result-object v0
    array-length v1, v0
    const/4 v2, 0x0
    :loop
    if-ge v2, v1, :done
    aget-object v3, v0, v2
    const/16 v4, 0x3a
    invoke-virtual {v3, v4}, Ljava/lang/String;->indexOf(I)I
    move-result v4
    if-lez v4, :next
    const/4 v5, 0x0
    invoke-virtual {v3, v5, v4}, Ljava/lang/String;->substring(II)Ljava/lang/String;
    move-result-object v5
    invoke-virtual {v5}, Ljava/lang/String;->trim()Ljava/lang/String;
    move-result-object v5
    invoke-virtual {v5, p0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v5
    if-eqz v5, :next
    add-int/lit8 v4, v4, 0x1
    invoke-virtual {v3, v4}, Ljava/lang/String;->substring(I)Ljava/lang/String;
    move-result-object v6
    invoke-virtual {v6}, Ljava/lang/String;->trim()Ljava/lang/String;
    move-result-object v6
    return-object v6
    :next
    add-int/lit8 v2, v2, 0x1
    goto :loop
    :done
    return-object p0
.end method
''' % DEFAULT_MAP

# Samsung's camera app reads its sizes, zoom and modes from samsung.android.*
# vendor keys that only Samsung's camera HAL publishes; on the Xiaomi HAL they are
# missing and the app found no preview size (forty-third takeover, 2026-12-12).
# CameraCharacteristics.get falls back to the standard key: the
# *StreamConfigurations lists to android.scaler.availableStreamConfigurations
# (same format,w,h,input quads), the rest to the same name without "samsung.".
# A key with no standard twin behaves as before (null, or the original error).
STREAM_KEYS = "|availablePreviewStreamConfigurations|availablePictureStreamConfigurations|availableFullPreviewStreamConfigurations|availableFullPictureStreamConfigurations|availableCropPreviewStreamConfigurations|availableCropPictureStreamConfigurations|availableSubPictureStreamConfigurations|availableThumbnailStreamConfigurations|availableVideoConfigurations|"

FALLBACK_METHODS = r'''
.method public static altName(Landroid/hardware/camera2/CameraCharacteristics$Key;)Ljava/lang/String;
    .locals 4
    invoke-virtual {p0}, Landroid/hardware/camera2/CameraCharacteristics$Key;->getName()Ljava/lang/String;
    move-result-object v0
    const-string v1, "samsung.android."
    invoke-virtual {v0, v1}, Ljava/lang/String;->startsWith(Ljava/lang/String;)Z
    move-result v1
    if-eqz v1, :none
    const-string v1, "samsung.android.scaler.availableHighSpeedVideoConfigurations"
    invoke-virtual {v0, v1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v1
    if-eqz v1, :notHs
    const-string v0, "android.control.availableHighSpeedVideoConfigurations"
    return-object v0
    :notHs
    const/16 v1, 0x2e
    invoke-virtual {v0, v1}, Ljava/lang/String;->lastIndexOf(I)I
    move-result v1
    add-int/lit8 v1, v1, 0x1
    invoke-virtual {v0, v1}, Ljava/lang/String;->substring(I)Ljava/lang/String;
    move-result-object v1
    new-instance v2, Ljava/lang/StringBuilder;
    invoke-direct {v2}, Ljava/lang/StringBuilder;-><init>()V
    const-string v3, "|"
    invoke-virtual {v2, v3}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    invoke-virtual {v2, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    invoke-virtual {v2, v3}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    invoke-virtual {v2}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v2
    const-string v3, "%s"
    invoke-virtual {v3, v2}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
    move-result v2
    if-eqz v2, :notStream
    const-string v0, "android.scaler.availableStreamConfigurations"
    return-object v0
    :notStream
    const-string v2, "Configurations"
    invoke-virtual {v1, v2}, Ljava/lang/String;->endsWith(Ljava/lang/String;)Z
    move-result v2
    if-nez v2, :none
    const/16 v1, 0x8
    invoke-virtual {v0, v1}, Ljava/lang/String;->substring(I)Ljava/lang/String;
    move-result-object v0
    return-object v0
    :none
    const/4 v0, 0x0
    return-object v0
.end method

.method public static getChar(Landroid/hardware/camera2/impl/CameraMetadataNative;Landroid/hardware/camera2/CameraCharacteristics$Key;)Ljava/lang/Object;
    .locals 5
    const/4 v0, 0x0
    const/4 v1, 0x0
    :try_a_start
    invoke-virtual {p0, p1}, Landroid/hardware/camera2/impl/CameraMetadataNative;->get(Landroid/hardware/camera2/CameraCharacteristics$Key;)Ljava/lang/Object;
    move-result-object v0
    :try_a_end
    .catch Ljava/lang/RuntimeException; {:try_a_start .. :try_a_end} :catch_a
    goto :after_a
    :catch_a
    move-exception v1
    :after_a
    if-eqz v0, :fb
    return-object v0
    :fb
    invoke-static {p1}, Landroid/hardware/camera2/XmosCameraIdMap;->altName(Landroid/hardware/camera2/CameraCharacteristics$Key;)Ljava/lang/String;
    move-result-object v2
    if-eqz v2, :fail
    :try_b_start
    invoke-virtual {p1}, Landroid/hardware/camera2/CameraCharacteristics$Key;->getNativeKey()Landroid/hardware/camera2/impl/CameraMetadataNative$Key;
    move-result-object v3
    invoke-virtual {v3}, Landroid/hardware/camera2/impl/CameraMetadataNative$Key;->getType()Ljava/lang/Class;
    move-result-object v3
    new-instance v4, Landroid/hardware/camera2/CameraCharacteristics$Key;
    invoke-direct {v4, v2, v3}, Landroid/hardware/camera2/CameraCharacteristics$Key;-><init>(Ljava/lang/String;Ljava/lang/Class;)V
    invoke-virtual {p0, v4}, Landroid/hardware/camera2/impl/CameraMetadataNative;->get(Landroid/hardware/camera2/CameraCharacteristics$Key;)Ljava/lang/Object;
    move-result-object v4
    :try_b_end
    .catch Ljava/lang/RuntimeException; {:try_b_start .. :try_b_end} :fail
    if-eqz v4, :fail
    return-object v4
    :fail
    if-eqz v1, :retnull
    throw v1
    :retnull
    const/4 v0, 0x0
    return-object v0
.end method
''' % STREAM_KEYS

CALL = ("    invoke-static {p1}, Landroid/hardware/camera2/XmosCameraIdMap;->map(Ljava/lang/String;)Ljava/lang/String;\n"
        "    move-result-object p1\n\n")

HOOKS = [
    ".method private blacklist getCameraCharacteristics(Ljava/lang/String;I)Landroid/hardware/camera2/CameraCharacteristics;",
    ".method private blacklist openCameraDeviceUserAsync(Ljava/lang/String;Landroid/hardware/camera2/CameraDevice$StateCallback;Ljava/util/concurrent/Executor;IIZ)Landroid/hardware/camera2/CameraDevice;",
]

def run(*a):
    print("+", " ".join(a)); subprocess.check_call(list(a))

def hook(text, header):
    if text.count(header) != 1: sys.exit("FATAL: %d matches for %s" % (text.count(header), header))
    start = text.index(header)
    m = re.compile(r"\n    \.(locals|registers) \d+\n").search(text, start)
    if not m or m.start() > text.index(".end method", start): sys.exit("FATAL: no .locals in " + header)
    return text[:m.end()] + CALL + text[m.end():]

def soften_hiddenapi(dex):
    """baksmali 2.5.2 knows hidden-API restrictions 0..5; Android 16 also uses 6
    (greylist-max-r) and baksmali then skips the class (android.hardware.Camera
    and Camera$Parameters here). Rewrite 6/7 to 5 (greylist-max-q) in the
    hiddenapi section; every flag there is a one-byte uleb128."""
    b = bytearray(dex)
    map_off = struct.unpack_from("<I", b, 0x34)[0]
    n = struct.unpack_from("<I", b, map_off)[0]
    for k in range(n):
        t, _, size, off = struct.unpack_from("<HHII", b, map_off + 4 + 12 * k)
        if t != 0xF000: continue
        sec_size = struct.unpack_from("<I", b, off)[0]
        ncls = struct.unpack_from("<I", b, 0x60)[0]
        changed = 0
        for i in range(off + 4 + 4 * ncls, off + sec_size):
            v = b[i]
            if v & 0x80: sys.exit("FATAL: multi-byte hiddenapi flag at %#x" % i)
            if (v & 7) > 5: b[i] = (v & ~7) | 5; changed += 1
        print("hiddenapi flags softened:", changed)
    return bytes(b)


# Infinity X's audioserver reads UidPackageState as (uid, List<PackageState>
# {packageName, targetSdk, isPlaybackCaptureAllowed}); Samsung's still writes
# (uid, List<String>). The guest's package table never parsed, so the host
# refused every guest AudioRecord ("invalid attr", Samsung Camera died at
# launch, 2026-12-13). writeToParcel now writes the host layout; targetSdk 36,
# playback capture not allowed.
UPS_WRITE = """.method public final writeToParcel(Landroid/os/Parcel;I)V
    .registers 10
    invoke-virtual {p1}, Landroid/os/Parcel;->dataPosition()I
    move-result v0
    const/4 v1, 0x0
    invoke-virtual {p1, v1}, Landroid/os/Parcel;->writeInt(I)V
    iget v1, p0, Lcom/android/media/permission/UidPackageState;->uid:I
    invoke-virtual {p1, v1}, Landroid/os/Parcel;->writeInt(I)V
    iget-object v1, p0, Lcom/android/media/permission/UidPackageState;->packageNames:Ljava/util/List;
    if-nez v1, :have
    const/4 v2, -0x1
    invoke-virtual {p1, v2}, Landroid/os/Parcel;->writeInt(I)V
    goto :done
    :have
    invoke-interface {v1}, Ljava/util/List;->size()I
    move-result v2
    invoke-virtual {p1, v2}, Landroid/os/Parcel;->writeInt(I)V
    const/4 v3, 0x0
    :loop
    if-ge v3, v2, :done
    const/4 v4, 0x1
    invoke-virtual {p1, v4}, Landroid/os/Parcel;->writeInt(I)V
    invoke-virtual {p1}, Landroid/os/Parcel;->dataPosition()I
    move-result v4
    const/4 v5, 0x0
    invoke-virtual {p1, v5}, Landroid/os/Parcel;->writeInt(I)V
    invoke-interface {v1, v3}, Ljava/util/List;->get(I)Ljava/lang/Object;
    move-result-object v5
    check-cast v5, Ljava/lang/String;
    invoke-virtual {p1, v5}, Landroid/os/Parcel;->writeString(Ljava/lang/String;)V
    const/16 v5, 0x24
    invoke-virtual {p1, v5}, Landroid/os/Parcel;->writeInt(I)V
    const/4 v5, 0x0
    invoke-virtual {p1, v5}, Landroid/os/Parcel;->writeInt(I)V
    invoke-virtual {p1}, Landroid/os/Parcel;->dataPosition()I
    move-result v5
    invoke-virtual {p1, v4}, Landroid/os/Parcel;->setDataPosition(I)V
    sub-int v6, v5, v4
    invoke-virtual {p1, v6}, Landroid/os/Parcel;->writeInt(I)V
    invoke-virtual {p1, v5}, Landroid/os/Parcel;->setDataPosition(I)V
    add-int/lit8 v3, v3, 0x1
    goto :loop
    :done
    invoke-virtual {p1}, Landroid/os/Parcel;->dataPosition()I
    move-result v1
    invoke-virtual {p1, v0}, Landroid/os/Parcel;->setDataPosition(I)V
    sub-int v2, v1, v0
    invoke-virtual {p1, v2}, Landroid/os/Parcel;->writeInt(I)V
    invoke-virtual {p1, v1}, Landroid/os/Parcel;->setDataPosition(I)V
    return-void
.end method
"""

def patch_ups(z, work):
    for n in sorted(x for x in z.namelist() if x.startswith("classes") and x.endswith(".dex")):
        if b"Lcom/android/media/permission/UidPackageState;" not in z.read(n): continue
        d = os.path.join(work, "u_" + n[:-4]); p = os.path.join(work, "u_" + n)
        open(p, "wb").write(soften_hiddenapi(z.read(n)))
        run("java", "-Xmx6g", "-jar", BAKSMALI, "d", "-a", API, p, "-o", d)
        f = os.path.join(d, "com/android/media/permission/UidPackageState.smali")
        if not os.path.exists(f): continue
        t = open(f, encoding="utf-8").read()
        m = re.search(r"(?ms)^\.method public final (?:[a-z-]+ )*writeToParcel\(Landroid/os/Parcel;I\)V$.*?^\.end method\n", t)
        assert m and "packageNames" in m.group(0), "UidPackageState.writeToParcel layout changed"
        t = t[:m.start()] + UPS_WRITE + t[m.end():]
        open(f, "w", encoding="utf-8", newline="\n").write(t)
        # Same smali 2.5.2 hidden-API flag bug as in main(): drop the keywords.
        kw = re.compile(r" (whitelist|greylist|blacklist|greylist-max-[opqr]|core-platform-api|test-api)(?= )")
        for root, _, files in os.walk(d):
            for fn in files:
                if not fn.endswith(".smali"): continue
                fp = os.path.join(root, fn); u = open(fp, encoding="utf-8").read()
                u2 = re.sub(r"(?m)^(\s*\.(?:method|field) [^\n]*)$", lambda m: kw.sub("", kw.sub("", m.group(1))), u)
                if u2 != u: open(fp, "w", encoding="utf-8", newline="\n").write(u2)
        o = os.path.join(work, "new_u_" + n)
        run("java", "-Xmx6g", "-jar", SMALI, "a", "-a", API, d, "-o", o)
        print("UidPackageState.writeToParcel rewritten in", n)
        return n, o
    sys.exit("FATAL: UidPackageState not found")

def main(stock, work, out):
    if os.path.isdir(work): shutil.rmtree(work)
    os.makedirs(work)
    z = zipfile.ZipFile(stock)
    names = sorted(n for n in z.namelist() if n.startswith("classes") and n.endswith(".dex"))
    target = None
    for n in names:
        if b"Landroid/hardware/camera2/CameraManager;" in z.read(n):
            d = os.path.join(work, n[:-4])
            p = os.path.join(work, n)
            open(p, "wb").write(soften_hiddenapi(z.read(n)))
            try: run("java", "-Xmx6g", "-jar", BAKSMALI, "d", "-a", API, p, "-o", d)
            except subprocess.CalledProcessError: print("skip", n); continue
            if os.path.exists(os.path.join(d, "android/hardware/camera2/CameraManager.smali")):
                target = (n, d); break
    if not target: sys.exit("FATAL: CameraManager not found")
    n, d = target
    cm = os.path.join(d, "android/hardware/camera2/CameraManager.smali")
    t = open(cm, encoding="utf-8").read()
    for h in HOOKS: t = hook(t, h)
    open(cm, "w", encoding="utf-8", newline="\n").write(t)
    cc = os.path.join(d, "android/hardware/camera2/CameraCharacteristics.smali")
    t = open(cc, encoding="utf-8").read()
    i = re.search(r"(?m)^\.method public (?:[a-z-]+ )*get\(Landroid/hardware/camera2/CameraCharacteristics\$Key;\)Ljava/lang/Object;$", t).start()
    j = t.index(".end method", i)
    body = t[i:j]
    old = "    invoke-virtual {p0, p1}, Landroid/hardware/camera2/impl/CameraMetadataNative;->get(Landroid/hardware/camera2/CameraCharacteristics$Key;)Ljava/lang/Object;"
    new = "    invoke-static {p0, p1}, Landroid/hardware/camera2/XmosCameraIdMap;->getChar(Landroid/hardware/camera2/impl/CameraMetadataNative;Landroid/hardware/camera2/CameraCharacteristics$Key;)Ljava/lang/Object;"
    assert body.count(old) == 1, "CameraCharacteristics.get layout changed"
    t = t[:i] + body.replace(old, new) + t[j:]
    open(cc, "w", encoding="utf-8", newline="\n").write(t)
    print("Samsung vendor-key fallback hooked into CameraCharacteristics.get")
    open(os.path.join(d, "android/hardware/camera2/XmosCameraIdMap.smali"), "w",
         encoding="utf-8", newline="\n").write(MAP_CLASS + FALLBACK_METHODS)
    print("camera ID map hooks:", len(HOOKS))
    # HyperOS's Qualcomm ImsService (org.codeaurora.ims, run for VoLTE) calls
    # android.telephony.TelephonyBaseUtilsStub.isMiuiRom(), a Xiaomi framework
    # class; without it the service died in ImsServiceSub.<init> (52nd takeover).
    os.makedirs(os.path.join(d, "android/telephony"), exist_ok=True)
    open(os.path.join(d, "android/telephony/TelephonyBaseUtilsStub.smali"), "w",
         encoding="utf-8", newline="\n").write(
        ".class public Landroid/telephony/TelephonyBaseUtilsStub;\n.super Ljava/lang/Object;\n\n"
        ".method public static isMiuiRom()Z\n    .registers 1\n    const/4 v0, 0x0\n    return v0\n.end method\n")
    print("TelephonyBaseUtilsStub added")
    # smali 2.5.2 writes the hidden-API flags wrong (public SDK methods such as
    # AudioManager.getDevices came out "blacklist" and every app hit
    # NoSuchMethodError, forty-second takeover). Drop the keywords so the dex
    # has no hiddenapi section; ART treats such members as public SDK.
    kw = re.compile(r" (whitelist|greylist|blacklist|greylist-max-[opqr]|core-platform-api|test-api)(?= )")
    stripped = 0
    for root, _, files in os.walk(d):
        for fn in files:
            if not fn.endswith(".smali"): continue
            fp = os.path.join(root, fn)
            t = open(fp, encoding="utf-8").read()
            t2, k = re.subn(r"(?m)^(\s*\.(?:method|field) [^\n]*)$", lambda m: kw.sub("", kw.sub("", m.group(1))), t)
            if t2 != t:
                open(fp, "w", encoding="utf-8", newline="\n").write(t2); stripped += 1
    print("hidden-API keywords stripped in", stripped, "classes")
    o = os.path.join(work, "new_" + n)
    run("java", "-Xmx6g", "-jar", SMALI, "a", "-a", API, d, "-o", o)
    un, uo = patch_ups(z, work)
    repl = {n: o, un: uo}
    assert un != n, "UidPackageState in the camera dex: merge the edits"
    tmp = out + ".tmp"
    with zipfile.ZipFile(tmp, "w") as zo:
        for i in z.infolist():
            if i.filename in repl:
                zo.write(repl[i.filename], i.filename, compress_type=zipfile.ZIP_STORED)
            else:
                zo.writestr(i, z.read(i.filename))
    os.replace(tmp, out)
    print("wrote", out)

if __name__ == "__main__":
    main(*sys.argv[1:4])
