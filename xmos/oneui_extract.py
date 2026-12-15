#!/usr/bin/env python3
"""Pull system/system_ext/product out of a Samsung firmware without unpacking it to disk.

Input (first argument) may be:
  * the firmware zip (holds AP_*.tar.md5),
  * the AP_*.tar.md5 itself,
  * super.img.lz4, or
  * super.img (sparse or raw).
Streams: zip -> AP tar -> super.img.lz4 -> lz4 -> Android sparse -> LP (dynamic partitions) -> <out>/<part>.img

usage: python -I oneui_extract.py <input> <outdir> [system system_ext product] [--sha]
"""
import hashlib, os, struct, sys, tarfile, zipfile

import lz4.frame

PIECE = 4 << 20
HEAD = 1 << 20  # LP geometry + primary metadata live well inside the first MiB


def open_super(path):
    low = path.lower()
    if low.endswith('.zip'):
        z = zipfile.ZipFile(path)
        aps = [n for n in z.namelist() if os.path.basename(n).startswith('AP_') and n.endswith(('.tar.md5', '.tar'))]
        if len(aps) != 1:
            sys.exit('zip: expected exactly one AP_*.tar.md5, found %r' % aps)
        print('zip -> %s' % aps[0])
        return open_super_tar(z.open(aps[0]))
    if low.endswith(('.tar.md5', '.tar')):
        return open_super_tar(open(path, 'rb'))
    if low.endswith('.lz4'):
        return lz4.frame.LZ4FrameFile(open(path, 'rb'), 'rb')
    return open(path, 'rb')


def open_super_tar(f):
    t = tarfile.open(fileobj=f, mode='r|')
    for m in t:
        print('  tar: %-40s %12d' % (m.name, m.size))
        if m.name == 'super.img.lz4':
            return lz4.frame.LZ4FrameFile(t.extractfile(m), 'rb')
        if m.name == 'super.img':
            return t.extractfile(m)
    sys.exit('no super.img(.lz4) in the AP tar')


def read_exact(f, n):
    b = bytearray()
    while len(b) < n:
        c = f.read(n - len(b))
        if not c:
            raise EOFError('stream ended early (%d of %d bytes)' % (len(b), n))
        b += c
    return bytes(b)


def chunks(f):
    """Yield (offset, kind, payload) in increasing offset order.
    kind 'data': payload is a reader callback(n) -> bytes, plus length; 'fill': (pattern4, length)."""
    first = read_exact(f, 28)
    magic, = struct.unpack_from('<I', first)
    if magic != 0xED26FF3A:
        # raw image: one long data run
        yield 0, 'data', (first, f)
        return
    _, major, minor, fhs, chs, blk, total_blks, total_chunks, _ = struct.unpack('<IHHHHIIII', first)
    if fhs > 28:
        read_exact(f, fhs - 28)
    print('sparse: %d blocks of %d, %d chunks -> %.2f GiB' % (total_blks, blk, total_chunks, total_blks * blk / 2**30))
    off = 0
    for _ in range(total_chunks):
        h = read_exact(f, chs)
        ctype, _, csz, tsz = struct.unpack_from('<HHII', h)
        n = csz * blk
        if ctype == 0xCAC1:
            yield off, 'raw', (n, f)
        elif ctype == 0xCAC2:
            yield off, 'fill', (read_exact(f, 4), n)
        elif ctype == 0xCAC3:
            pass
        elif ctype == 0xCAC4:
            read_exact(f, 4)
        else:
            sys.exit('unknown sparse chunk type %#x' % ctype)
        off += n


def parse_lp(head):
    g = 4096
    magic, ssize = struct.unpack_from('<II', head, g)
    if magic != 0x616C4467:
        sys.exit('no LP geometry at 4096 (magic %#x): not a super image?' % magic)
    max_size, slots, lbs = struct.unpack_from('<III', head, g + 40)
    m = 4096 + 4096 * 2  # reserved + geometry + backup geometry; slot 0 primary metadata
    hm, major, minor, hsize = struct.unpack_from('<IHHI', head, m)
    if hm != 0x414C5030:
        sys.exit('no LP metadata header (magic %#x)' % hm)
    tables_size, = struct.unpack_from('<I', head, m + 44)
    desc = struct.unpack_from('<12I', head, m + 80)
    t = m + hsize
    (p_off, p_n, p_sz), (e_off, e_n, e_sz) = desc[0:3], desc[3:6]
    extents = [struct.unpack_from('<QIQI', head, t + e_off + i * e_sz) for i in range(e_n)]
    parts = {}
    for i in range(p_n):
        b = head[t + p_off + i * p_sz: t + p_off + (i + 1) * p_sz]
        name = b[:36].split(b'\0')[0].decode()
        attrs, first, num, group = struct.unpack_from('<IIII', b, 36)
        ex = extents[first:first + num]
        parts[name] = ex
    print('LP v%d.%d, %d slot(s), partitions:' % (major, minor, slots))
    for n, ex in parts.items():
        print('  %-24s %8.1f MiB in %d extent(s)' % (n, sum(e[0] for e in ex) * 512 / 2**20, len(ex)))
    return parts


class Writer:
    def __init__(self, parts, want, outdir):
        self.maps = []  # (super_start, super_end, file, file_offset)
        self.files = {}
        for w in want:
            name = w if w in parts else (w + '_a' if w + '_a' in parts else None)
            if not name:
                sys.exit('partition %s not in super (have: %s)' % (w, ', '.join(parts)))
            ex = parts[name]
            size = sum(e[0] for e in ex) * 512
            if size == 0:
                sys.exit('partition %s is empty in slot 0' % name)
            p = os.path.join(outdir, w + '.img')
            f = open(p, 'wb')
            f.truncate(size)
            self.files[w] = (p, f, size)
            fo = 0
            for nsec, ttype, tdata, tsrc in ex:
                if ttype == 0 and tsrc == 0:
                    self.maps.append((tdata * 512, tdata * 512 + nsec * 512, f, fo))
                fo += nsec * 512
        self.maps.sort(key=lambda x: x[0])

    def write(self, off, data):
        end = off + len(data)
        for s, e, f, fo in self.maps:
            if e <= off or s >= end:
                continue
            a, b = max(s, off), min(e, end)
            f.seek(fo + a - s)
            f.write(data[a - off:b - off])

    def close(self):
        for p, f, size in self.files.values():
            f.close()


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    sha = '--sha' in sys.argv
    if len(args) < 2:
        sys.exit(__doc__)
    src, outdir, want = args[0], args[1], args[2:] or ['system', 'system_ext', 'product']
    os.makedirs(outdir, exist_ok=True)
    f = open_super(src)
    head = bytearray(HEAD)
    writer = None
    pending = []  # data that arrived before the metadata was parsed
    done = 0

    def feed(off, data):
        nonlocal writer
        if off < HEAD:
            n = min(len(data), HEAD - off)
            head[off:off + n] = data[:n]
        if writer is None:
            pending.append((off, bytes(data)))
            if off + len(data) >= HEAD:
                writer = Writer(parse_lp(bytes(head)), want, outdir)
                for o, d in pending:
                    writer.write(o, d)
                pending.clear()
        else:
            writer.write(off, data)

    for off, kind, p in chunks(f):
        if kind == 'data':  # raw image
            first, fh = p
            feed(0, first)
            o = len(first)
            while True:
                b = fh.read(PIECE)
                if not b:
                    break
                feed(o, b)
                o += len(b)
            done = o
        elif kind == 'raw':
            n, fh = p
            o = off
            while n:
                b = read_exact(fh, min(PIECE, n))
                feed(o, b)
                o += len(b)
                n -= len(b)
            done = o
        elif kind == 'fill':
            pat, n = p
            if pat != b'\0\0\0\0' or writer is None:
                o = off
                while n:
                    k = min(PIECE, n)
                    feed(o, pat * (k // 4))
                    o += k
                    n -= k
        if done and done % (512 << 20) < PIECE:
            print('  %.1f GiB read' % (done / 2**30), flush=True)
    if writer is None:
        sys.exit('super image smaller than its metadata area')
    writer.close()
    for w, (p, _, size) in writer.files.items():
        with open(p, 'rb') as fh:
            sb = fh.read(2048)
        kind = 'erofs' if struct.unpack_from('<I', sb, 1024)[0] == 0xE0F5E1E2 else \
               'ext4' if struct.unpack_from('<H', sb, 1080)[0] == 0xEF53 else 'UNKNOWN'
        line = '%-12s %6.2f GiB  %s' % (w, size / 2**30, kind)
        if sha:
            h = hashlib.sha256()
            with open(p, 'rb') as fh:
                for b in iter(lambda: fh.read(PIECE), b''):
                    h.update(b)
            line += '  sha256 ' + h.hexdigest()
        print(line)
        if kind == 'UNKNOWN':
            sys.exit('%s: no erofs/ext4 superblock, extraction is wrong' % w)


if __name__ == '__main__':
    main()
