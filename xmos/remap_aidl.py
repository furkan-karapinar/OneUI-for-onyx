"""Rewrite the transaction codes in Samsung's audio AIDL client stubs (Bp*) to
HyperOS's, so a Samsung guest can talk to HyperOS's audioserver: the two
number the same methods differently (sixty-eighth takeover: Parcel errors,
audioserver at 80% CPU, YouTube stuck). Usage, in a dir with h/ and g/ libs and
their llvm-objdump -d -C .dis files: python remap_aidl.py LIB...; writes p_LIB."""
import re,struct,sys
STRATEGY_ROLE_WITH_VECTOR = {'setDevicesRoleForStrategy', 'removeDevicesRoleForStrategy'}

def codes(path):
    r={}; cur=None
    lines = open(path, encoding='utf-8', errors='replace').read().splitlines()
    for i, ln in enumerate(lines):
        m=re.match(r'^([0-9a-f]+) <(.*)>:',ln)
        if m:
            mm=re.match(r'android::media::Bp(\w+)::(\w+)\(',m.group(2)); cur=(mm.group(1),mm.group(2)) if mm else None; continue
        if cur:
            m=re.match(r'\s*([0-9a-f]+):\s+mov\s+w1, #(0x[0-9a-f]+|\d+)',ln)
            if m and cur[1] in STRATEGY_ROLE_WITH_VECTOR:
                # The first positive MOV writes a parcelable's presence flag.
                # The transaction code is passed just before flags and BLR.
                tail = lines[i + 1:i + 3]
                if len(tail) != 2 or not re.search(r':\s+mov\s+w4,\s*wzr\b', tail[0]) or not re.search(r':\s+blr\s+x8\b', tail[1]):
                    continue
            if m: r.setdefault(cur,(int(m.group(2),0),int(m.group(1),16))); cur=None
    return r
# HyperOS's strategies/volume groups carry Xiaomi usages (19) that Samsung's
# AudioAttributes.Builder rejects: system_server died in AudioService
# (sixty-ninth takeover). Left unanswered, Samsung falls back to its defaults.
BLOCK={'listAudioProductStrategies','getProductStrategyFromAudioAttributes',
       'listAudioVolumeGroups','getVolumeGroupFromAudioAttributes',
       # Samsung's system sounds (ACH_*.ogg) carry a haptic channel; with haptic
       # playback "supported", HyperOS mixed three channels into the speaker
       # output: crackle and stutter (seventy-third takeover). Unanswered, it
       # reads as unsupported and the players drop the haptic channel.
       'isHapticPlaybackSupported'}
def seg(d):
    phoff,=struct.unpack_from("<Q",d,0x20); phn,=struct.unpack_from("<H",d,0x38); L=[]
    for i in range(phn):
        o=phoff+i*56; typ,=struct.unpack_from("<I",d,o)
        if typ==1: off,va,_,fsz=struct.unpack_from("<QQQQ",d,o+8); L.append((va,off,fsz))
    return L
for l in sys.argv[1:]:
    h=codes('h/'+l+'.dis'); g=codes('g/'+l+'.dis'); d=bytearray(open('g/'+l,'rb').read()); S=seg(d); n=0; skip=[]
    if l == 'audiopolicy-aidl-cpp.so':
        for name in STRATEGY_ROLE_WITH_VECTOR:
            key = ('AudioPolicyService', name)
            if key not in h or key not in g:
                sys.exit('FATAL: transaction site not found for ' + name)
    for k,(gc,va) in g.items():
        if k[1] in BLOCK: hc=0xfff0
        elif k not in h:
            skip.append(k)
            if k[0] not in ('AudioPolicyService','AudioFlingerService'): continue
            hc=0xfff0   # Samsung-only: an unknown code, so HyperOS answers UNKNOWN_TRANSACTION
        else: hc=h[k][0]
        if hc==gc: continue
        fo=[off+va-v for v,off,fs in S if v<=va<v+fs][0]
        w,=struct.unpack_from("<I",d,fo); assert w==0x52800001|(gc<<5),(k,hex(w))
        struct.pack_into("<I",d,fo,0x52800001|(hc<<5)); n+=1
    open('p_'+l,'wb').write(d); print(l,'remapped',n,'guest-only',skip)
