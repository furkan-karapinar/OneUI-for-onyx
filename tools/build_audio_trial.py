"""One-shot Samsung audioserver compatibility trial, based on the tested UI build."""
import hashlib
import struct
import subprocess
import sys
import zipfile
import zlib
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'xmos'))
from dextool import Dex, find_method

out = root/'out/rom/audio-trial'
out.mkdir(parents=True, exist_ok=True)
align = Path.home()/'AppData/Local/Android/Sdk/build-tools/36.0.0/zipalign.exe'

def require(cond):
    if not cond:
        raise ValueError("Unsupported input for the onyx audio trial")

def checked(path, digest):
    p = root/path
    require(hashlib.sha256(p.read_bytes()).hexdigest() == digest)
    return p

def method(b, cls, name):
    d = Dex(b, 0)
    require(d.ver == '039')
    [(_, _, _, _, off)] = find_method([('dex', b, [d])], cls, name)
    return d, off

def samsung_packages(b):
    stock = checked('out/xmos/fw/framework.jar','d4c7ddeed194be6084167d6d0fc84af4efbf1e67648da8834d487d4d61753a8e')
    with zipfile.ZipFile(stock) as z:
        raw = z.read('classes6.dex')
    args = ('Lcom/android/media/permission/UidPackageState;', 'writeToParcel')
    src,s = method(raw,*args)
    dst,t = method(b,*args)
    a,c = src.code(s),dst.code(t)
    require((a['n'], c['n'], a['tries'], c['tries']) == (34,96,0,0))
    # Keep all other classes (including the IMS edits). Check every copied reference.
    for _,op,u in src.insns(s):
        require(op in (0x6e,0x0a,0x12,0x52,0x54,0x91,0x0e))
        if op == 0x6e:
            require(src.method(u[1]) == dst.method(u[1]))
        elif op in (0x52,0x54):
            require(src.field(u[1]) == dst.field(u[1]))
    b[t:t+8] = raw[s:s+8]
    b[t+8:t+12] = bytes(4)
    b[t+16:t+16+c['n']*2] = bytes(2*(c['n']-a['n'])) + raw[s+16:s+16+a['n']*2]

def samsung_controller(b):
    dx,off = method(b,'Lcom/android/server/audio/XmosPermCtl;', 'get')
    [pc] = [pc for pc,op,u in dx.insns(off) if op == 0x13 and list(u)==[0x313,0x71]]
    struct.pack_into('<H',b,off+16+2*pc+2,0x68)

def build(path, name, entry, edit):
    tmp = out/('raw-'+name)
    with zipfile.ZipFile(path) as z, zipfile.ZipFile(tmp,'w') as dst:
        data = bytearray(z.read(entry))
        n = len(data)
        edit(data)
        require(len(data)==n)
        data[12:32] = hashlib.sha1(data[32:]).digest()
        struct.pack_into('<I', data, 8, zlib.adler32(data[12:]))
        for item in z.infolist():
            dst.writestr(item,data if item.filename==entry else z.read(item))
    subprocess.run([align,'-f','4',tmp,out/name],check=True)
    with zipfile.ZipFile(path) as z,zipfile.ZipFile(out/name) as candidate:
        require(z.namelist()==candidate.namelist() and candidate.testzip() is None)
        require(all(candidate.read(i)==(data if i==entry else z.read(i)) for i in z.namelist()))

if __name__=='__main__':
    build(checked('out/rom/crash-test/aligned.jar','46cf2c0f27ad0cd609c1250d7d40f03aac34d78c432e7ea708e46c622fa06107'),
          'framework.jar','classes6.dex',samsung_packages)
    build(checked('out/rom/stage/services_patched.jar','a56d1babbebb252ef06257722fc78faa7de02196dbf2235a4176e21fb65d7b21'),
          'services.jar','classes.dex',samsung_controller)
    lines = ['b80e77ecb6c3883d29fd62447cf3c031eaadd2f3852a76b7941d73e857fa3cda  /system/framework/framework.jar',
             'a56d1babbebb252ef06257722fc78faa7de02196dbf2235a4176e21fb65d7b21  /system/framework/services.jar']
    for name in ('framework.jar','services.jar'):
        lines.append(hashlib.sha256((out/name).read_bytes()).hexdigest()+'  '+name)
    (out/'checksums').write_text('\n'.join(lines)+'\n',encoding='ascii',newline='\n')
