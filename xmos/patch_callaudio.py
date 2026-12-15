"""Pass over framework_patched.jar: One UI call audio on Qualcomm's HAL.

Samsung's Telecom announces calls with AudioManager.setParameters
"g_call_sim_slot=0xNN" and "g_call_state=N" (low byte 1 idle, 2 active).
HyperOS's Qualcomm audio HAL only acts on "vsid=..;call_state=..", so in the
57th takeover the call connected with no microphone or earpiece. Translate.
  python -P patch_callaudio.py framework_patched.jar WORKDIR
"""
import os, re, shutil, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_framework import soften_hiddenapi, run, BAKSMALI, SMALI, API

HELPER = r'''.class public Landroid/media/XmosCallAudio;
.super Ljava/lang/Object;

.field private static sSlot:I

.method public static onParams(Ljava/lang/String;)V
    .registers 6
    if-nez p0, :ok
    return-void
    :ok
    const-string v0, "g_call_sim_slot=0x"
    invoke-virtual {p0, v0}, Ljava/lang/String;->startsWith(Ljava/lang/String;)Z
    move-result v1
    if-eqz v1, :notslot
    const/16 v1, 0x12
    const/16 v2, 0x14
    invoke-virtual {p0}, Ljava/lang/String;->length()I
    move-result v3
    if-ge v3, v2, :slotparse
    return-void
    :slotparse
    invoke-virtual {p0, v1, v2}, Ljava/lang/String;->substring(II)Ljava/lang/String;
    move-result-object v0
    const/16 v1, 0x10
    :try_start_0
    invoke-static {v0, v1}, Ljava/lang/Integer;->parseInt(Ljava/lang/String;I)I
    move-result v0
    sput v0, Landroid/media/XmosCallAudio;->sSlot:I
    :try_end_0
    .catch Ljava/lang/Exception; {:try_start_0 .. :try_end_0} :bad
    :bad
    return-void
    :notslot
    const-string v0, "g_call_state="
    invoke-virtual {p0, v0}, Ljava/lang/String;->startsWith(Ljava/lang/String;)Z
    move-result v1
    if-nez v1, :state
    return-void
    :state
    const/16 v1, 0xd
    invoke-virtual {p0, v1}, Ljava/lang/String;->substring(I)Ljava/lang/String;
    move-result-object v0
    const-string v1, ";"
    const/4 v2, 0x2
    invoke-virtual {v0, v1, v2}, Ljava/lang/String;->split(Ljava/lang/String;I)[Ljava/lang/String;
    move-result-object v0
    const/4 v1, 0x0
    aget-object v0, v0, v1
    :try_start_1
    invoke-static {v0}, Ljava/lang/Integer;->parseInt(Ljava/lang/String;)I
    move-result v0
    :try_end_1
    .catch Ljava/lang/Exception; {:try_start_1 .. :try_end_1} :bad
    and-int/lit16 v0, v0, 0xff
    const/4 v1, 0x2
    if-eq v0, v1, :st
    const/4 v0, 0x1
    :st
    sget v1, Landroid/media/XmosCallAudio;->sSlot:I
    const/4 v2, 0x2
    if-ne v1, v2, :vs1
    const-string v1, "299651072"
    goto :vsok
    :vs1
    const-string v1, "297816064"
    :vsok
    new-instance v2, Ljava/lang/StringBuilder;
    invoke-direct {v2}, Ljava/lang/StringBuilder;-><init>()V
    const-string v3, "vsid="
    invoke-virtual {v2, v3}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    invoke-virtual {v2, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    const-string v3, ";call_state="
    invoke-virtual {v2, v3}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    invoke-virtual {v2, v0}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;
    const-string v3, ";call_type=UNKNOWN"
    invoke-virtual {v2, v3}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    invoke-virtual {v2}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v2
    const-string v3, "XmosCallAudio"
    invoke-static {v3, v2}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I
    invoke-static {v2}, Landroid/media/AudioSystem;->setParameters(Ljava/lang/String;)I
    return-void
.end method
'''

def main(jar, work):
    if os.path.isdir(work): shutil.rmtree(work)
    os.makedirs(work)
    z = zipfile.ZipFile(jar)
    n = next(n for n in sorted(z.namelist()) if n.endswith(".dex")
             and b"Landroid/media/AudioManager;" in z.read(n) and b"AudioManager.java" in z.read(n))
    p = os.path.join(work, n); d = os.path.join(work, "d")
    open(p, "wb").write(soften_hiddenapi(z.read(n)))
    run("java", "-Xmx6g", "-jar", BAKSMALI, "d", "-a", API, p, "-o", d)
    f = os.path.join(d, "android/media/AudioManager.smali")
    t = open(f, encoding="utf-8").read()
    m = re.search(r"(?m)^\.method public (?:[a-z-]+ )*setParameters\(Ljava/lang/String;\)V\n    \.registers \d+\n", t)
    if not m: sys.exit("FATAL: AudioManager.setParameters not found")
    t = t[:m.end()] + "\n    invoke-static {p1}, Landroid/media/XmosCallAudio;->onParams(Ljava/lang/String;)V\n" + t[m.end():]
    open(f, "w", encoding="utf-8", newline="\n").write(t)
    open(os.path.join(d, "android/media/XmosCallAudio.smali"), "w", encoding="utf-8", newline="\n").write(HELPER)
    kw = re.compile(r" (whitelist|greylist|blacklist|greylist-max-[opqr]|core-platform-api|test-api)(?= )")
    for root, _, files in os.walk(d):
        for fn in files:
            if not fn.endswith(".smali"): continue
            fp = os.path.join(root, fn); s = open(fp, encoding="utf-8").read()
            s2 = re.sub(r"(?m)^(\s*\.(?:method|field) [^\n]*)$", lambda m: kw.sub("", kw.sub("", m.group(1))), s)
            if s2 != s: open(fp, "w", encoding="utf-8", newline="\n").write(s2)
    o = os.path.join(work, "new.dex")
    run("java", "-Xmx6g", "-jar", SMALI, "a", "-a", API, d, "-o", o)
    tmp = jar + ".tmp"
    with zipfile.ZipFile(tmp, "w") as zo:
        for e in z.infolist():
            if e.filename == n: zo.write(o, n, compress_type=zipfile.ZIP_STORED)
            else: zo.writestr(e, z.read(e.filename))
    z.close(); os.replace(tmp, jar)
    print("AudioManager.setParameters: Samsung call state mapped to Qualcomm vsid in", n)

if __name__ == "__main__":
    main(*sys.argv[1:3])
