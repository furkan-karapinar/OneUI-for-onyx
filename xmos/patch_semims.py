"""Second pass over framework_patched.jar: SemImsManager.connectService.

When com.sec.imsservice is hidden (XMOS_HIDE_SEC_IMS=1, so Qualcomm's IMS
owns VoLTE) SemImsManager registers a RESTART receiver with no export flag;
Android 16 throws and system_server (Telecom) dies (54th takeover). Pass
RECEIVER_EXPORTED (2) instead.
  python -P patch_semims.py framework_patched.jar WORKDIR
"""
import os, re, shutil, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_framework import soften_hiddenapi, run, BAKSMALI, SMALI, API

def main(jar, work):
    if os.path.isdir(work): shutil.rmtree(work)
    os.makedirs(work)
    z = zipfile.ZipFile(jar)
    n = next(n for n in z.namelist() if n.endswith(".dex")
             and b"Lcom/samsung/android/ims/SemImsManager;" in z.read(n))
    p = os.path.join(work, n); d = os.path.join(work, "d")
    open(p, "wb").write(soften_hiddenapi(z.read(n)))
    run("java", "-Xmx6g", "-jar", BAKSMALI, "d", "-a", API, p, "-o", d)
    f = os.path.join(d, "com/samsung/android/ims/SemImsManager.smali")
    t = open(f, encoding="utf-8").read()
    i = t.index("connectService()V"); j = t.index(".end method", i)
    b = t[i:j]
    old = "invoke-virtual {v1, v2, v0}, Landroid/content/Context;->registerReceiver(Landroid/content/BroadcastReceiver;Landroid/content/IntentFilter;)Landroid/content/Intent;"
    new = "const/4 v3, 0x2\n\n    invoke-virtual {v1, v2, v0, v3}, Landroid/content/Context;->registerReceiver(Landroid/content/BroadcastReceiver;Landroid/content/IntentFilter;I)Landroid/content/Intent;"
    assert b.count(old) == 1 and b.count(".registers 4") == 1
    b = b.replace(old, new).replace(".registers 4", ".registers 5")
    open(f, "w", encoding="utf-8", newline="\n").write(t[:i] + b + t[j:])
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
    print("SemImsManager receiver flag patched in", n)

if __name__ == "__main__":
    main(*sys.argv[1:3])
