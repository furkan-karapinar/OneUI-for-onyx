"""Patched copy of HyperOS's libaudio_aidl_conversion_common_{cpp,ndk}.so for One UI.

Samsung's audio client sets its own output/input flags (MUSIC, DYNAMIC,
SHORT_DURATION, ...; input BCMGR, REMOTEMIC, SMART_VIEW). HyperOS's conversion
rejects unknown bits with BAD_VALUE, so every AudioTrack failed: no ringtones,
media or system sounds (fifty-eighth takeover). Each exported
legacy2aidl_audio_{output,input}_flags_t_int32_t_mask thunk now jumps to a
cave that keeps only the bits this library knows, then the original body.
  python -P patch_audioflags.py IN.so OUT.so NM_EXE
"""
import struct, subprocess, sys

KEEP = {"legacy2aidl_audio_output_flags_t_int32_t_mask": 0xd01ee7ff,
        "legacy2aidl_audio_input_flags_t_int32_t_mask": 0xe00007ff,
        "legacy2aidl_audio_flags_mask_t_int32_t_mask": 0x9001fffd}

def b_to(src, dst): return 0x14000000 | (((dst - src) >> 2) & 0x3ffffff)
def b_target(ins, pc):
    off = ins & 0x3ffffff
    if off & 0x2000000: off -= 0x4000000
    return pc + off * 4

def main(src, dst, nm):
    d = bytearray(open(src, "rb").read())
    syms = {}
    for line in subprocess.run([nm, "-D", "--defined-only", src], capture_output=True, text=True).stdout.splitlines():
        p = line.split()
        for k in KEEP:
            if len(p) == 3 and k in p[2]: syms[k] = int(p[0], 16)
    assert len(syms) == len(KEEP), syms
    # executable PT_LOAD: extend into the file padding after it for the cave
    phoff, = struct.unpack_from("<Q", d, 0x20); phn, = struct.unpack_from("<H", d, 0x38)
    for i in range(phn):
        o = phoff + i * 56
        typ, flg = struct.unpack_from("<II", d, o)
        if typ == 1 and flg & 1:
            off, va, _, fsz, msz = struct.unpack_from("<QQQQQ", d, o + 8)
            cave = (va + fsz + 15) & ~15; ph = o; break
    nxt = min(struct.unpack_from("<Q", d, phoff + i * 56 + 8)[0] for i in range(phn)
              if struct.unpack_from("<I", d, phoff + i * 56)[0] == 1 and struct.unpack_from("<Q", d, phoff + i * 56 + 8)[0] > off)
    assert cave + 64 <= nxt and all(x == 0 for x in d[cave:cave + 64]), "no cave room"
    c = cave
    for k, keep in KEEP.items():
        t = syms[k]
        bti, br = struct.unpack_from("<II", d, t)
        assert bti == 0xd503245f and br >> 26 == 5, hex(br)
        impl = b_target(br, t + 4)
        # hook the body itself: the library's own callers (attributes, io
        # flags) reach it directly, not through the exported thunk
        first, = struct.unpack_from("<I", d, impl)
        code = [0x52800010 | ((keep & 0xffff) << 5),      # movz w16, #lo
                0x72a00010 | ((keep >> 16) << 5),          # movk w16, #hi, lsl 16
                0x0a100000,                                # and w0, w0, w16
                first,                                     # original first insn
                b_to(c + 16, impl + 4)]
        assert first in (0xd503233f, 0xd503245f) or first >> 22 == 0x344 or first >> 24 == 0xa9 or first >> 22 == 0x3a6, hex(first)
        struct.pack_into("<5I", d, c, *code)
        struct.pack_into("<I", d, impl, b_to(impl, c))
        print("%s: body 0x%x -> cave 0x%x first 0x%08x keep 0x%08x" % (k, impl, c, first, keep))
        c += 20
    newsz = c - off
    struct.pack_into("<QQ", d, ph + 8 + 24, newsz, newsz)
    open(dst, "wb").write(d)

if __name__ == "__main__":
    main(*sys.argv[1:4])
