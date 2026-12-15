#!/usr/bin/env python3
"""Minimal payload.bin extractor for full OTAs (one partition).
Usage: payload_extract.py <payload.bin|ota.zip> <partition> <out.img>
Supports REPLACE, REPLACE_BZ, REPLACE_XZ, ZERO operations (full OTA)."""
import bz2, lzma, struct, sys, zipfile

def varint(b, i):
    r = s = 0
    while True:
        c = b[i]; i += 1
        r |= (c & 0x7f) << s; s += 7
        if c < 0x80:
            return r, i

def fields(b):
    i, out = 0, []
    while i < len(b):
        k, i = varint(b, i)
        f, t = k >> 3, k & 7
        if t == 0:
            v, i = varint(b, i)
        elif t == 2:
            n, i = varint(b, i); v = b[i:i + n]; i += n
        elif t == 1:
            v = b[i:i + 8]; i += 8
        elif t == 5:
            v = b[i:i + 4]; i += 4
        else:
            raise ValueError("wire type %d" % t)
        out.append((f, v))
    return out

def main():
    src, part, outp = sys.argv[1:4]
    if src.endswith(".zip"):
        z = zipfile.ZipFile(src)
        info = z.getinfo("payload.bin")
        f = open(src, "rb")
        f.seek(info.header_offset)
        h = f.read(30)
        n, m = struct.unpack("<HH", h[26:30])
        base = info.header_offset + 30 + n + m
    else:
        f = open(src, "rb"); base = 0
    f.seek(base)
    hdr = f.read(24)
    assert hdr[:4] == b"CrAU", "not a payload"
    ver, mlen = struct.unpack(">QQ", hdr[4:20])
    slen = struct.unpack(">I", hdr[20:24])[0] if ver >= 2 else 0
    manifest = f.read(mlen)
    data_off = base + 24 + mlen + slen
    bs = 4096
    for fn, v in fields(manifest):
        if fn == 3:
            bs = v
    for fn, v in fields(manifest):
        if fn != 13:
            continue
        pf = fields(v)
        name = [x for k, x in pf if k == 1][0].decode()
        if name != part:
            continue
        ops = [x for k, x in pf if k == 8]
        with open(outp, "wb") as o:
            for opb in ops:
                op = dict(); exts = []
                for k, x in fields(opb):
                    if k == 6:
                        exts.append(dict(fields(x)))
                    else:
                        op[k] = x
                typ = op.get(1, 0); doff = op.get(2, 0); dlen = op.get(3, 0)
                f.seek(data_off + doff); d = f.read(dlen)
                if typ == 0:
                    pass
                elif typ == 1:
                    d = bz2.decompress(d)
                elif typ == 8:
                    d = lzma.decompress(d)
                elif typ == 6:
                    d = None
                else:
                    raise SystemExit("unsupported op %d (delta OTA?)" % typ)
                pos = 0
                for e in exts:
                    sb, nb = e.get(1, 0), e.get(2, 0)
                    o.seek(sb * bs)
                    if d is None:
                        o.write(b"\0" * (nb * bs))
                    else:
                        o.write(d[pos:pos + nb * bs]); pos += nb * bs
        print("ok", name, len(ops), "ops")
        return
    raise SystemExit("partition not found: " + part)

main()
