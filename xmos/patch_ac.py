"""Make Samsung's libaudioclient (One UI) share AudioFlinger's control block
layout with HyperOS: Samsung's audio_track_cblk_t carries ramp-volume fields
(+0xe8..0xfb) and is 0x100 bytes, AOSP/HyperOS's is 0xe8, so the client put
audio 24 bytes after where HyperOS's AudioFlinger reads it: a tick every
buffer turn in PCM, garbled offload MP3 (seventy-sixth takeover). Buffers now
start at cblk+0xe8 and the ramp fields, which would overlap them, are never
used. Usage: python patch_ac.py IN OUT"""
import struct,sys,re
d=bytearray(open(sys.argv[1],'rb').read())
def seg():
    phoff,=struct.unpack_from("<Q",d,0x20); phn,=struct.unpack_from("<H",d,0x38)
    for i in range(phn):
        o=phoff+i*56; t,=struct.unpack_from("<I",d,o)
        if t==1:
            off,va,_,fsz=struct.unpack_from("<QQQQ",d,o+8)
            yield va,off,fsz
S=list(seg())
def fo(va): return [off+va-v for v,off,f in S if v<=va<v+f][0]
def rd(va): return struct.unpack_from("<I",d,fo(va))[0]
def wr(va,w): struct.pack_into("<I",d,fo(va),w)
A=dict(a.split('=') for a in sys.argv[3:])
for k in ('track','record'):            # add xD, xN, #0x100  ->  #0xe8
    va=int(A[k],16); w=rd(va); assert (w&0xffc00000)==0x91000000 and (w>>10)&0xfff==0x100,(k,hex(w))
    wr(va,(w&~(0xfff<<10))|(0xe8<<10))
for k,ins in (('isramp',[0x52800000,0xd65f03c0]),('rampstate',[0xd65f03c0])):
    va=int(A[k],16)
    # The entry must stay a BTI landing pad (bti c, or paciasp, which also is
    # one): plain mov/ret there is SIGILL under BTI (seventy-seventh takeover).
    if rd(va)==0xd503245f: va+=4
    else: wr(va,0xd503245f); va+=4
    for i,w in enumerate(ins): wr(va+4*i,w)
# HyperOS's audio policy cannot see guest apps' permissions, so any track
# whose attributes carry tags (Samsung's sound picker, ringtones) was refused:
# "audio attributes tags not allowed" (seventy-eighth takeover). The nop right
# after createTrack_l copies mAttributes into the request becomes
# strb wzr, [x0, #0x10]: tags[0] = 0 (memcpy returns the request's copy).
if 'tags' in A:
    va=int(A['tags'],16); assert rd(va)==0xd503201f,'not a nop'; wr(va,0x3900401f)
open(sys.argv[2],'wb').write(d); print('patched')
