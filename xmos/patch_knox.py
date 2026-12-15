#!/usr/bin/env python3
"""Report Samsung Knox status as "everything is fine" in the One UI 8 guest
(S911BXXS9EZCI) running on the Xiaomi POCO F7 (onyx) vendor. Personal use,
user-accepted risk (2026-12-13): Samsung apps' integrity checks are answered
locally; no TEE/attestation keys are faked and Samsung Pay hardware paths are
untouched.

  python -P patch_knox.py IN_framework.jar IN_services.jar WORKDIR OUT_framework.jar OUT_services.jar

Inputs (used read-only):
  out/xmos/fw/fp2.jar             currently deployed patched framework.jar
  out/xmos/sp/services_patched.jar currently deployed patched services.jar
Outputs land in out/xmos/knox/ (named by the caller). samsung's own jars are
never overwritten.

Patches (each located in smali first; nothing is guessed):
 1. com.android.server.IcccManagerService.getSecureData(I)I (services.jar,
    classes.dex): the only server side of ICCC getSecureData, the read every
    Samsung app (Health, Secure Folder, ...) uses for the Knox status bits
    (FLAG_WB_STATUS warranty bit, FLAG_KAP_STATUS, FLAG_TRUSTBOOT_STATUS,
    FLAG_SYSSCOPE_STATUS ...). The value normally comes from Samsung's TEE
    (iccc_readData_platform native, Knox ICCC TA); that hardware does not
    exist on onyx. Every status flag now reads 0, which DAR's own
    IntegrityStatus.statusToString calls "Normal".
 2. com.android.server.IcccManagerService.getTrustedBootData()I (services.jar,
    classes.dex): same server, TEE trusted-boot verdict. Now 0 = "Normal".
 3. com.samsung.android.knoxguard.service.KnoxGuardSeService.getTAStateSetError(Z)I
    (services.jar, classes2.dex): the real path for every Knox Guard state
    read (KnoxGuardSeService.getTAState and KnoxGuardNative.getTAState both
    funnel here). tz_getTAState talks to Samsung's secure world; without it
    the wrapper comes back KGTA_FAILED (-1000) and the clamp at the end of
    this method turns that into 5 = KG_STATE_ERROR. Now returns 0 =
    KG_STATE_PRENORMAL (nothing provisioned, healthy personal state).
 4. com.samsung.android.iccc.IntegrityControlCheckCenter.getSecureData(I)I
    and getTrustedBootData()I (framework.jar, classes.dex): the app-facing
    ICCC client. Belt and braces for 1/2: even if the "iccc" service entry
    is missing on a build, Samsung apps read 0 = "Normal" instead of an
    error. Both methods are declared-synchronized and may throw
    RemoteException; the replacement keeps the monitor and the annotation.

Framework KnoxGuardManager/KnoxPatch-style warranty bit reads go through the
system_server services above or system properties (xmos/knox_props.txt).
"""
import os, re, shutil, struct, subprocess, sys, zipfile

SMALI_DIR = os.path.join(os.path.expanduser("~"), "tools", "smali")
BAKSMALI = os.path.join(SMALI_DIR, "baksmali-2.5.2.jar")
SMALI = os.path.join(SMALI_DIR, "smali-2.5.2.jar")
API = "29"

def run(*a):
    print("+", " ".join(a))
    subprocess.run(a, check=True)

def soften(dex):
    """baksmali 2.5.2 does not know hidden-API restriction 6/7 (Android 16);
    rewrite every flag to 5 so classes do not get skipped. One-byte uleb128."""
    b = bytearray(dex)
    map_off = struct.unpack_from("<I", b, 0x34)[0]
    n = struct.unpack_from("<I", b, map_off)[0]
    for k in range(n):
        t, _, size, off = struct.unpack_from("<HHII", b, map_off + 4 + 12 * k)
        if t != 0xF000:
            continue
        sec = struct.unpack_from("<I", b, off)[0]
        ncls = struct.unpack_from("<I", b, 0x60)[0]
        changed = 0
        for i in range(off + 4 + 4 * ncls, off + sec):
            v = b[i]
            if v & 0x80:
                sys.exit("FATAL: multi-byte hiddenapi flag at %#x" % i)
            if (v & 7) > 5:
                b[i] = (v & ~7) | 5
                changed += 1
        print("hiddenapi flags softened:", changed)
    return bytes(b)

def replace_method(text, header_re, body, tag):
    """Replace a whole method with `body`; header must match exactly once."""
    pat = re.compile(header_re, re.M)
    ms = list(pat.finditer(text))
    if len(ms) != 1:
        sys.exit("FATAL: %s: %d header matches" % (tag, len(ms)))
    m = ms[0]
    end = text.index(".end method", m.start())
    # keep any leading comment lines above the header
    return text[:m.start()] + body + text[end + len(".end method\n"):]

GET_SECURE = """.method public final declared-synchronized getSecureData(I)I
    .registers 3
    monitor-enter p0
    :try_start_1
    const/4 v0, 0x0
    :try_end_2
    .catchall {:try_start_1 .. :try_end_2} :catchall_4
    monitor-exit p0
    return v0
    :catchall_4
    move-exception v0
    :try_start_5
    monitor-exit p0
    :try_end_5
    .catchall {:try_start_5 .. :try_end_5} :catchall_4
    throw v0
.end method
"""

GET_TRUSTBOOT = """.method public final declared-synchronized getTrustedBootData()I
    .registers 3
    monitor-enter p0
    :try_start_1
    const/4 v0, 0x0
    :try_end_2
    .catchall {:try_start_1 .. :try_end_2} :catchall_4
    monitor-exit p0
    return v0
    :catchall_4
    move-exception v0
    :try_start_5
    monitor-exit p0
    :try_end_5
    .catchall {:try_start_5 .. :try_end_5} :catchall_4
    throw v0
.end method
"""

GET_TA_STATE_SET_ERROR = """.method public final getTAStateSetError(Z)I
    .registers 5
    # xmos Knox error fix: no Samsung TEE on this phone; the native
    # tz_getTAState comes back KGTA_FAILED and this method clamped it to
    # KG_STATE_ERROR (5). Report KG_STATE_PRENORMAL (0) instead.
    const/4 v0, 0x0
    return v0
.end method
"""

GET_SECURE_CLIENT = """.method public declared-synchronized getSecureData(I)I
    .registers 3
    .annotation system Ldalvik/annotation/Throws;
        value = {
            Landroid/os/RemoteException;
        }
    .end annotation
    monitor-enter p0
    :try_start_1
    const/4 v0, 0x0
    :try_end_2
    .catchall {:try_start_1 .. :try_end_2} :catchall_4
    monitor-exit p0
    return v0
    :catchall_4
    move-exception v0
    :try_start_5
    monitor-exit p0
    :try_end_5
    .catchall {:try_start_5 .. :try_end_5} :catchall_4
    throw v0
.end method
"""

GET_TRUSTBOOT_CLIENT = """.method public declared-synchronized getTrustedBootData()I
    .registers 3
    .annotation system Ldalvik/annotation/Throws;
        value = {
            Landroid/os/RemoteException;
        }
    .end annotation
    monitor-enter p0
    :try_start_1
    const/4 v0, 0x0
    :try_end_2
    .catchall {:try_start_1 .. :try_end_2} :catchall_4
    monitor-exit p0
    return v0
    :catchall_4
    move-exception v0
    :try_start_5
    monitor-exit p0
    :try_end_5
    .catchall {:try_start_5 .. :try_end_5} :catchall_4
    throw v0
.end method
"""

def patch_dex(z, name, work, targets):
    """targets: list of (class_path, header_regex, body, tag). Returns the
    new dex bytes; exits if a target is missing."""
    raw = z.read(name)
    if b"iccc_readData_platform" not in raw and b"getTAState" not in raw \
            and b"IntegrityControlCheckCenter" not in raw:
        return raw
    p = os.path.join(work, "k_" + name)
    open(p, "wb").write(soften(raw))
    d = os.path.join(work, "kd_" + name[:-4])
    shutil.rmtree(d, ignore_errors=True)
    run("java", "-Xmx6g", "-jar", BAKSMALI, "d", "-a", API, p, "-o", d)
    for class_path, header, body, tag in targets:
        f = os.path.join(d, class_path)
        if not os.path.exists(f):
            sys.exit("FATAL: %s: %s not found" % (tag, class_path))
        t = open(f, encoding="utf-8").read()
        t2 = replace_method(t, header, body, tag)
        open(f, "w", encoding="utf-8", newline="\n").write(t2)
        print("patched", tag, "->", class_path)
    # smali 2.5.2 writes hidden-API keywords wrong (see patch_framework.py);
    # strip them so ART treats members as public SDK.
    kw = re.compile(r" (whitelist|greylist|blacklist|greylist-max-[opqr]|core-platform-api|test-api)(?= )")
    for root, _, files in os.walk(d):
        for fn in files:
            if not fn.endswith(".smali"):
                continue
            fp = os.path.join(root, fn)
            t = open(fp, encoding="utf-8").read()
            t2, k = re.subn(r"(?m)^(\s*\.(?:method|field) [^\n]*)$",
                            lambda m: kw.sub("", kw.sub("", m.group(1))), t)
            if t2 != t:
                open(fp, "w", encoding="utf-8", newline="\n").write(t2)
    o = os.path.join(work, "knew_" + name)
    run("java", "-Xmx6g", "-jar", SMALI, "a", "-a", API, d, "-o", o)
    return open(o, "rb").read()

def patch_services(stock, work, out):
    z = zipfile.ZipFile(stock)
    repl = {}
    repl["classes.dex"] = patch_dex(z, "classes.dex", work, [
        (r"com/android/server/IcccManagerService.smali",
         r"^\.method public final declared-synchronized getSecureData\(I\)I$",
         GET_SECURE, "1. ICCC getSecureData -> 0 (Normal)"),
        (r"com/android/server/IcccManagerService.smali",
         r"^\.method public final declared-synchronized getTrustedBootData\(\)I$",
         GET_TRUSTBOOT, "2. ICCC getTrustedBootData -> 0 (Normal)"),
    ])
    repl["classes2.dex"] = patch_dex(z, "classes2.dex", work, [
        (r"com/samsung/android/knoxguard/service/KnoxGuardSeService.smali",
         r"^\.method public final getTAStateSetError\(Z\)I$",
         GET_TA_STATE_SET_ERROR, "3. KnoxGuard getTAStateSetError -> 0 (PRENORMAL)"),
    ])
    tmp = out + ".tmp"
    with zipfile.ZipFile(tmp, "w") as zo:
        for i in z.infolist():
            data = repl.get(i.filename)
            if data is not None:
                zo.writestr(i, data)
            else:
                zo.writestr(i, z.read(i.filename))
    os.replace(tmp, out)
    print("wrote", out)

def patch_framework(stock, work, out):
    z = zipfile.ZipFile(stock)
    repl = {"classes6.dex": patch_dex(z, "classes6.dex", work, [
        (r"com/samsung/android/iccc/IntegrityControlCheckCenter.smali",
         r"^\.method public declared-synchronized getSecureData\(I\)I$",
         GET_SECURE_CLIENT, "4a. ICCC client getSecureData -> 0 (Normal)"),
        (r"com/samsung/android/iccc/IntegrityControlCheckCenter.smali",
         r"^\.method public declared-synchronized getTrustedBootData\(\)I$",
         GET_TRUSTBOOT_CLIENT, "4b. ICCC client getTrustedBootData -> 0 (Normal)"),
    ])}
    tmp = out + ".tmp"
    with zipfile.ZipFile(tmp, "w") as zo:
        for i in z.infolist():
            data = repl.get(i.filename)
            if data is not None:
                zo.writestr(i, data)
            else:
                zo.writestr(i, z.read(i.filename))
    os.replace(tmp, out)
    print("wrote", out)

def main(fw, sp, work, out_fw, out_sp):
    if os.path.isdir(work):
        shutil.rmtree(work)
    os.makedirs(work)
    patch_framework(fw, work, out_fw)
    patch_services(sp, work, out_sp)
    # verify both jars still open and keep their dex set
    for j in (out_fw, out_sp):
        z = zipfile.ZipFile(j)
        dexes = sorted(n for n in z.namelist() if n.endswith(".dex"))
        bad = z.testzip()
        if bad is not None:
            sys.exit("FATAL: %s corrupt at %s" % (j, bad))
        print(j, "->", dexes)

if __name__ == "__main__":
    main(*sys.argv[1:6])
