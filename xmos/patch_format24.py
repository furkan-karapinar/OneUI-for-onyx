"""Make HyperOS's libaudio_aidl_conversion_common_ndk.so report the Qualcomm
HAL's INT_32 PCM profiles as 24-bit packed, so the guest audioserver (Samsung)
opens deep_buffer at 24 bits like HyperOS's primary output. Samsung's mixer
wrote 32-bit PCM the Xiaomi HAL played as crackle or silence (sixty-sixth
takeover). Usage: python -P patch_format24.py IN.so OUT.so NM_EXE"""
import struct, subprocess, sys
SYM = "aidl2legacy_AudioFormatDescription_audio_format_t"
def b_to(src, dst, op=0x14000000): return op | (((dst - src) >> 2) & 0x3ffffff)
def main(src, dst, nm):
    d = bytearray(open(src, "rb").read())
    t = [int(l.split()[0], 16) for l in subprocess.run([nm, "-D", "--defined-only", src],
         capture_output=True, text=True).stdout.splitlines() if "4aidl7android49" + SYM in l]
    assert len(t) == 1, t; t = t[0]
    bti, br = struct.unpack_from("<II", d, t)
    assert bti == 0xd503245f and br >> 26 == 5, hex(br)
    off26 = br & 0x3ffffff; off26 -= (1 << 26) if off26 & (1 << 25) else 0
    impl = t + 4 + off26 * 4
    phoff, = struct.unpack_from("<Q", d, 0x20); phn, = struct.unpack_from("<H", d, 0x38)
    for i in range(phn):
        o = phoff + i * 56
        typ, flg = struct.unpack_from("<II", d, o)
        if typ == 1 and flg & 1:
            off, va, _, fsz, msz = struct.unpack_from("<QQQQQ", d, o + 8); ph = o; break
    c = (va + fsz + 15) & ~15
    assert all(x == 0 for x in d[c:c + 64]), "no cave room"
    code = [0xa9bf7bfd,               # stp x29, x30, [sp, #-16]!
            0x910003fd,               # mov x29, sp
            b_to(c + 8, impl, 0x94000000),  # bl impl
            0xf1000c1f,               # cmp x0, #3   (ok, AUDIO_FORMAT_PCM_32_BIT)
            0x54000041,               # b.ne +8
            0xd28000c0,               # mov x0, #6   (AUDIO_FORMAT_PCM_24_BIT_PACKED)
            0xa8c17bfd,               # ldp x29, x30, [sp], #16
            0xd65f03c0]               # ret
    struct.pack_into("<8I", d, c, *code)
    struct.pack_into("<I", d, t + 4, b_to(t + 4, c))
    newsz = c + 32 - off
    struct.pack_into("<QQ", d, ph + 8 + 24, newsz, newsz)
    open(dst, "wb").write(d); print("thunk 0x%x impl 0x%x cave 0x%x" % (t, impl, c))
if __name__ == "__main__": main(*sys.argv[1:4])
