"""Build a one-boot Android compatibility test against this ROM's exact framework."""
import hashlib
import tempfile
import struct
import subprocess
import sys
import zipfile
import zlib
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "xmos"))
from dextool import Dex, uleb
from patch_framework import soften_hiddenapi, BAKSMALI, SMALI

base = root / "out/rom/stage/framework_patched.jar"
work = root / "out/rom/crash-test"
expected = "b80e77ecb6c3883d29fd62447cf3c031eaadd2f3852a76b7941d73e857fa3cda"
sig = "call(Landroid/net/Uri;Ljava/lang/String;Ljava/lang/String;Landroid/os/Bundle;)Landroid/os/Bundle;"
# Keep the provider's permission enforcement. The caller handles null in isDexDisplay.
body = """
    .registers 8
    invoke-virtual {p1}, Landroid/net/Uri;->getAuthority()Ljava/lang/String;
    move-result-object p1
    :try_start_x
    invoke-virtual {p0, p1, p2, p3, p4}, Landroid/content/ContentResolver;->call(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Landroid/os/Bundle;)Landroid/os/Bundle;
    move-result-object v0
    :try_end_x
    .catch Ljava/lang/SecurityException; {:try_start_x .. :try_end_x} :denied_x
    return-object v0

    :denied_x
    move-exception v0
    const-string/jumbo v1, "com.sec.android.app.launcher.settings"
    invoke-virtual {v1, p1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2
    if-eqz v2, :rethrow_x
    const-string/jumbo v1, "get_internal_Dex_status"
    invoke-virtual {v1, p2}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2
    if-eqz v2, :rethrow_x
    const-string/jumbo v1, "internal_dex_status"
    invoke-virtual {v1, p3}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2
    if-eqz v2, :rethrow_x
    if-nez p4, :rethrow_x
    invoke-static {}, Landroid/app/ActivityThread;->currentPackageName()Ljava/lang/String;
    move-result-object v2
    const-string/jumbo v1, "com.android.systemui"
    invoke-virtual {v1, v2}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2
    if-eqz v2, :rethrow_x
    const-string/jumbo v1, "OneUiDexTrial"
    const-string/jumbo v2, "SystemUI: using local display state"
    invoke-static {v1, v2}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I
    const/4 v1, 0x0
    return-object v1
    :rethrow_x
    throw v0
.end method"""

def check(ok, label):
    if not ok:
        raise ValueError(label)

def u32(data, i):
    return struct.unpack_from("<I", data, i)[0]

def section(data, kind):
    pos = u32(data, 52)
    for i in range(u32(data, pos)):
        t, _, _, off = struct.unpack_from("<HHII", data, pos + 4 + 12*i)
        if t == kind:
            return off
    raise ValueError(hex(kind))

def generate(src):
    tree = work / "classes"
    check(not tree.exists(), "use a fresh work directory")
    (work / "classes.dex").write_bytes(soften_hiddenapi(src))
    subprocess.run(["java","-Xmx4g","-jar",BAKSMALI,"d","-a","29","classes.dex","-o","classes"],cwd=work,check=True)
    sm = tree / "android/content/ContentResolver.smali"
    text = sm.read_text(encoding="utf8")
    start = text.index(sig + "\n") + len(sig)
    end = text.index(".end method",start) + len(".end method")
    check(".registers 5" in text[start:end] and "->getAuthority()" in text[start:end], "unexpected source")
    sm.write_text(text[:start] + body + text[end:], encoding="utf8", newline="\n")
    subprocess.run(["java","-Xmx4g","-jar",SMALI,"a","-a","29","classes","-o","new.dex"],cwd=work,check=True)


def members(d, pos):
    if not pos:
        return
    sizes = []
    for _ in range(4):
        n, pos = uleb(d.b, pos)
        sizes.append(n)
    for kind, count in enumerate(sizes):
        idx = 0
        for _ in range(count):
            delta, pos = uleb(d.b, pos)
            idx += delta
            access, pos = uleb(d.b, pos)
            if kind > 1:
                co, pos = uleb(d.b, pos)
            yield kind, idx, access

def verify(src, built):
    old, new = Dex(src,0), Dex(built,0)
    for off, method in [(64,'type'),(72,'proto'),(80,'field'),(88,'method')]:
        check(u32(src,off)==u32(built,off),method)
        for i in range(u32(src,off)):
            check(getattr(old,method)(i)==getattr(new,method)(i), (method,i))
    check(old.n_cls == new.n_cls, "class count")
    changes = []
    for (name,p),(other,q) in zip(old.classes(),new.classes()):
        check(name == other and list(members(old,p)) == list(members(new,q)), name)
        for (i,_,a),(_,_,b) in zip(old.methods_of(p),new.methods_of(q)):
            check(bool(a)==bool(b), i)
            if not a:
                continue
            if old.method(i)!="Landroid/content/ContentResolver;->"+sig and src[a+4:a+6]!=built[b+4:b+6]:
                check(struct.unpack_from("<H",src,a+4)>=struct.unpack_from("<H",built,b+4),i)
                built[b+4:b+6]=src[a+4:a+6]
            if src[a:a+8] == built[b:b+8] and src[a+12:a+16+2*u32(src,a+12)] == built[b+12:b+16+2*u32(built,b+12)]:
                continue
            def normalize(d,c):
                for pc, op, units in d.insns(c):
                    if op in (26,27):
                        yield ("string",units[0]>>8,d.string(units[1]+(units[2]<<16 if op==27 else 0)))
                    else:
                        yield (op,units)
            if src[a:a+8]!=built[b:b+8] or list(normalize(old,a))!=list(normalize(new,b)):
                changes.append(old.method(i))
    print("changed methods",len(changes),changes[:4])
    check(changes==["Landroid/content/ContentResolver;->"+sig],"unexpected code changes")

def package(src):
    built = bytearray((work/"new.dex").read_bytes())
    verify(src,built)
    # Preserve all original member flags, including values unknown to smali 2.5.
    h, k = section(src,0xf000), section(built,0xf000)
    print("flags", u32(src,h),u32(built,k))
    check(u32(src,h)==u32(built,k),"flag layout")
    # dexlib2 2.5 emits an unaligned last hiddenapi section. ART 16 rejects it.
    table = u32(built,52)
    entry = table+4+12*(u32(built,table)-2)
    check(struct.unpack_from("<HHII",built,entry)==(0xf000,0,1,k),"last section")
    pad = (-k) % 4
    check(k+pad+u32(src,h)<=table,"not enough padding for aligned metadata")
    built[k:k+pad] = bytes(pad)
    k += pad
    struct.pack_into("<I",built,entry+8,k)
    built[k:k+u32(src,h)] = src[h:h+u32(src,h)]
    built[12:32] = hashlib.sha1(built[32:]).digest()
    struct.pack_into("<I",built,8,zlib.adler32(built[12:]))
    with zipfile.ZipFile(base) as source, zipfile.ZipFile(work/"framework.jar","w") as out:
        for info in source.infolist():
            out.writestr(info, built if info.filename=="classes.dex" else source.read(info))
    with zipfile.ZipFile(work/"framework.jar") as out:
        check(out.testzip() is None,"bad archive")
    align = Path.home()/"AppData/Local/Android/Sdk/build-tools/36.0.0/zipalign.exe"
    subprocess.run([align,"-f","4",work/"framework.jar",work/"aligned.jar"],check=True)
    subprocess.run([align,"-c","4",work/"aligned.jar"],check=True)
    trial = work/"aligned.jar"
    digest = hashlib.sha256(trial.read_bytes()).hexdigest()
    with zipfile.ZipFile(trial) as result, zipfile.ZipFile(base) as stock:
        check(result.namelist()==stock.namelist(),"jar entries")
        for name in stock.namelist():
            check(result.read(name)==(built if name=="classes.dex" else stock.read(name)), name)
    # No activation marker. Each trial requires explicit arming after ART preflight.
    with zipfile.ZipFile(work/"oneui_dex_trial.zip","w") as module:
        for name in ("module.prop","post-fs-data.sh","aasa.rule"):
            module.write(root/"tools/oneui_dex_trial"/name,name)
        module.writestr("checksums",f"{expected}  /system/framework/framework.jar\n{digest}  trial.jar\n")
        module.write(trial,"trial.jar")

if __name__ == "__main__":
    work.mkdir(exist_ok=True, parents=True)
    work = Path(tempfile.mkdtemp(prefix="build-",dir=work))
    print("Build folder",work)
    check(hashlib.sha256(base.read_bytes()).hexdigest() == expected, "base changed")
    with zipfile.ZipFile(base) as z:
        src = z.read("classes.dex")
    generate(src)
    package(src)
