#!/usr/bin/env python3
"""Minimal dex reader/patcher for Android 16 jars (dex 035-041, incl. the 041
multi-dex container that baksmali/dexlib2 only half reads).

  dextool.py methods JAR CLASS_SUBSTR          list methods of matching classes
  dextool.py dump    JAR CLASS METHOD          disassemble a method (code-unit offsets)
  dextool.py calls   JAR METHOD_SUBSTR          call sites of a method, with enclosing method
  dextool.py strings JAR SUBSTR                 methods that load a const-string containing SUBSTR

Patching is done from patch_services.py, which imports this module.
"""
import struct, sys, zipfile, zlib, hashlib

# ---- instruction sizes (code units) and short names ----
SIZE = [1] * 256
NAME = ["op%02x" % i for i in range(256)]
def _set(lo, hi, size, name):
    for i in range(lo, hi + 1):
        SIZE[i] = size; NAME[i] = name if lo == hi else "%s_%02x" % (name, i)
for lo, hi, s, n in [
    (0x00,0x00,1,"nop"),(0x01,0x01,1,"move"),(0x02,0x02,2,"move/from16"),(0x03,0x03,3,"move/16"),
    (0x04,0x04,1,"move-wide"),(0x05,0x05,2,"move-wide/from16"),(0x06,0x06,3,"move-wide/16"),
    (0x07,0x07,1,"move-object"),(0x08,0x08,2,"move-object/from16"),(0x09,0x09,3,"move-object/16"),
    (0x0a,0x0a,1,"move-result"),(0x0b,0x0b,1,"move-result-wide"),(0x0c,0x0c,1,"move-result-object"),
    (0x0d,0x0d,1,"move-exception"),(0x0e,0x0e,1,"return-void"),(0x0f,0x0f,1,"return"),
    (0x10,0x10,1,"return-wide"),(0x11,0x11,1,"return-object"),(0x12,0x12,1,"const/4"),
    (0x13,0x13,2,"const/16"),(0x14,0x14,3,"const"),(0x15,0x15,2,"const/high16"),
    (0x16,0x16,2,"const-wide/16"),(0x17,0x17,3,"const-wide/32"),(0x18,0x18,5,"const-wide"),
    (0x19,0x19,2,"const-wide/high16"),(0x1a,0x1a,2,"const-string"),(0x1b,0x1b,3,"const-string/jumbo"),
    (0x1c,0x1c,2,"const-class"),(0x1d,0x1d,1,"monitor-enter"),(0x1e,0x1e,1,"monitor-exit"),
    (0x1f,0x1f,2,"check-cast"),(0x20,0x20,2,"instance-of"),(0x21,0x21,1,"array-length"),
    (0x22,0x22,2,"new-instance"),(0x23,0x23,2,"new-array"),(0x24,0x24,3,"filled-new-array"),
    (0x25,0x25,3,"filled-new-array/range"),(0x26,0x26,3,"fill-array-data"),(0x27,0x27,1,"throw"),
    (0x28,0x28,1,"goto"),(0x29,0x29,2,"goto/16"),(0x2a,0x2a,3,"goto/32"),(0x2b,0x2b,3,"packed-switch"),
    (0x2c,0x2c,3,"sparse-switch"),(0x2d,0x31,2,"cmp"),
    (0x32,0x32,2,"if-eq"),(0x33,0x33,2,"if-ne"),(0x34,0x34,2,"if-lt"),(0x35,0x35,2,"if-ge"),
    (0x36,0x36,2,"if-gt"),(0x37,0x37,2,"if-le"),
    (0x38,0x38,2,"if-eqz"),(0x39,0x39,2,"if-nez"),(0x3a,0x3a,2,"if-ltz"),(0x3b,0x3b,2,"if-gez"),
    (0x3c,0x3c,2,"if-gtz"),(0x3d,0x3d,2,"if-lez"),
    (0x44,0x51,2,"aget/aput"),
    (0x52,0x52,2,"iget"),(0x53,0x53,2,"iget-wide"),(0x54,0x54,2,"iget-object"),(0x55,0x55,2,"iget-boolean"),
    (0x56,0x58,2,"iget-bcs"),(0x59,0x59,2,"iput"),(0x5a,0x5a,2,"iput-wide"),(0x5b,0x5b,2,"iput-object"),
    (0x5c,0x5f,2,"iput-x"),
    (0x60,0x60,2,"sget"),(0x61,0x61,2,"sget-wide"),(0x62,0x62,2,"sget-object"),(0x63,0x63,2,"sget-boolean"),
    (0x64,0x66,2,"sget-x"),(0x67,0x67,2,"sput"),(0x68,0x68,2,"sput-wide"),(0x69,0x69,2,"sput-object"),
    (0x6a,0x6d,2,"sput-x"),
    (0x6e,0x6e,3,"invoke-virtual"),(0x6f,0x6f,3,"invoke-super"),(0x70,0x70,3,"invoke-direct"),
    (0x71,0x71,3,"invoke-static"),(0x72,0x72,3,"invoke-interface"),
    (0x74,0x74,3,"invoke-virtual/range"),(0x75,0x75,3,"invoke-super/range"),(0x76,0x76,3,"invoke-direct/range"),
    (0x77,0x77,3,"invoke-static/range"),(0x78,0x78,3,"invoke-interface/range"),
    (0x7b,0x8f,1,"unop"),(0x90,0xaf,2,"binop"),(0xb0,0xcf,1,"binop/2addr"),
    (0xd0,0xd7,2,"binop/lit16"),(0xd8,0xe2,2,"binop/lit8"),
    (0xfa,0xfa,4,"invoke-polymorphic"),(0xfb,0xfb,4,"invoke-polymorphic/range"),
    (0xfc,0xfc,3,"invoke-custom"),(0xfd,0xfd,3,"invoke-custom/range"),
    (0xfe,0xfe,2,"const-method-handle"),(0xff,0xff,2,"const-method-type")]:
    _set(lo, hi, s, n)

def uleb(d, o):
    r = s = 0
    while True:
        b = d[o]; o += 1; r |= (b & 0x7f) << s; s += 7
        if b < 0x80: return r, o

class Dex:
    """One dex (or one sub-dex of a 041 container) inside the bytes `buf`.
    All offsets returned are absolute positions in `buf`."""
    def __init__(self, buf, hoff):
        self.b = buf; self.h = hoff
        u = lambda o: struct.unpack_from("<I", buf, hoff + o)[0]
        self.ver = buf[hoff+4:hoff+7].decode()
        self.file_size = u(32)
        self.n_str, self.o_str = u(56), u(60)
        self.n_typ, self.o_typ = u(64), u(68)
        self.n_proto, self.o_proto = u(72), u(76)
        self.n_fld, self.o_fld = u(80), u(84)
        self.n_meth, self.o_meth = u(88), u(92)
        self.n_cls, self.o_cls = u(96), u(100)
        # 041 container: every offset (ids and data) is absolute from the
        # container start, and the string table is shared by all sub-dexes.
        # Older versions: one dex per buffer, starting at 0. Either way, base 0.
        self.base = 0
        self._sc = {}

    def ids(self, o):
        return o
    def string(self, i):
        if i in self._sc: return self._sc[i]
        so = struct.unpack_from("<I", self.b, self.ids(self.o_str) + 4*i)[0]
        n, p = uleb(self.b, self.base + so)
        e = self.b.index(b"\0", p)
        s = self.b[p:e].decode("utf-8", "replace"); self._sc[i] = s
        return s
    def type(self, i):
        return self.string(struct.unpack_from("<I", self.b, self.ids(self.o_typ) + 4*i)[0])
    def field(self, i):
        c, t, n = struct.unpack_from("<HHI", self.b, self.ids(self.o_fld) + 8*i)
        return "%s->%s:%s" % (self.type(c), self.string(n), self.type(t))
    def proto(self, i):
        sh, rt, po = struct.unpack_from("<III", self.b, self.ids(self.o_proto) + 12*i)
        args = ""
        if po:
            n = struct.unpack_from("<I", self.b, self.base + po)[0]
            args = "".join(self.type(struct.unpack_from("<H", self.b, self.base + po + 4 + 2*k)[0]) for k in range(n))
        return "(%s)%s" % (args, self.type(rt))
    def method(self, i):
        c, p, n = struct.unpack_from("<HHI", self.b, self.ids(self.o_meth) + 8*i)
        return "%s->%s%s" % (self.type(c), self.string(n), self.proto(p))

    def classes(self):
        for k in range(self.n_cls):
            o = self.ids(self.o_cls) + 32*k
            ci, acc, sup, ifo, src, ann, cdo, sv = struct.unpack_from("<8I", self.b, o)
            yield self.type(ci), cdo
    def methods_of(self, cdo):
        """yields (method_idx, access, code_item_abs_offset or 0)"""
        if not cdo: return
        p = self.base + cdo
        sf, p = uleb(self.b, p); inf, p = uleb(self.b, p)
        dm, p = uleb(self.b, p); vm, p = uleb(self.b, p)
        for _ in range(sf + inf):
            _, p = uleb(self.b, p); _, p = uleb(self.b, p)
        for cnt in (dm, vm):
            idx = 0
            for _ in range(cnt):
                d, p = uleb(self.b, p); a, p = uleb(self.b, p); c, p = uleb(self.b, p)
                idx += d
                yield idx, a, (self.base + c) if c else 0
    def code(self, co):
        regs, ins, outs, tries, dbg, n = struct.unpack_from("<HHHHII", self.b, co)
        return dict(regs=regs, ins=ins, outs=outs, tries=tries, dbg=dbg, n=n, insns=co + 16)

    def insns(self, co):
        """yields (pc, opcode, [code units]) skipping payloads"""
        c = self.code(co); base = c["insns"]; n = c["n"]; pc = 0
        while pc < n:
            u0 = struct.unpack_from("<H", self.b, base + 2*pc)[0]
            op = u0 & 0xff
            if op == 0 and u0 in (0x100, 0x200, 0x300):  # payloads
                if u0 == 0x100: sz = 4 + struct.unpack_from("<H", self.b, base+2*pc+2)[0]*2
                elif u0 == 0x200: sz = 2 + struct.unpack_from("<H", self.b, base+2*pc+2)[0]*4
                else:
                    w, cnt = struct.unpack_from("<HI", self.b, base+2*pc+2); sz = 4 + (w*cnt + 1)//2
                yield pc, -1, None; pc += sz; continue
            sz = SIZE[op]
            yield pc, op, list(struct.unpack_from("<%dH" % sz, self.b, base + 2*pc))
            pc += sz

    def fmt(self, pc, op, u):
        if op < 0: return "<payload>"
        nm = NAME[op]; a = (u[0] >> 8)
        if op in (0x1a,): return "%s v%d, %r" % (nm, a, self.string(u[1]))
        if op in (0x1b,): return "%s v%d, %r" % (nm, a, self.string(u[1] | u[2] << 16))
        if op in (0x1c, 0x1f, 0x22): return "%s v%d, %s" % (nm, a, self.type(u[1]))
        if op in (0x20, 0x23): return "%s v%d, v%d, %s" % (nm, a & 15, a >> 4, self.type(u[1]))
        if 0x52 <= op <= 0x5f: return "%s v%d, v%d, %s" % (nm, a & 15, a >> 4, self.field(u[1]))
        if 0x60 <= op <= 0x6d: return "%s v%d, %s" % (nm, a, self.field(u[1]))
        if 0x6e <= op <= 0x72 or op == 0xfc or op == 0x24:
            cnt = a >> 4; g = a & 15; r = [u[2] & 15, (u[2] >> 4) & 15, (u[2] >> 8) & 15, u[2] >> 12, g][:cnt]
            tgt = self.method(u[1]) if op != 0xfc else "call_site@%d" % u[1]
            return "%s {%s}, %s" % (nm, ",".join("v%d" % x for x in r), tgt)
        if 0x74 <= op <= 0x78:
            return "%s {v%d..+%d}, %s" % (nm, u[2], a, self.method(u[1]))
        if 0x38 <= op <= 0x3d: return "%s v%d, ->%d" % (nm, a, pc + struct.unpack("<h", struct.pack("<H", u[1]))[0])
        if 0x32 <= op <= 0x37: return "%s v%d, v%d, ->%d" % (nm, a & 15, a >> 4, pc + struct.unpack("<h", struct.pack("<H", u[1]))[0])
        if op == 0x28: return "goto ->%d" % (pc + struct.unpack("b", bytes([a]))[0])
        if op == 0x29: return "goto/16 ->%d" % (pc + struct.unpack("<h", struct.pack("<H", u[1]))[0])
        if op == 0x12: return "const/4 v%d, %d" % (a & 15, ((a >> 4) ^ 8) - 8)
        if op == 0x13: return "const/16 v%d, %d" % (a, struct.unpack("<h", struct.pack("<H", u[1]))[0])
        if op in (0x0a, 0x0b, 0x0c, 0x0d, 0x0f, 0x10, 0x11, 0x1d, 0x1e, 0x27): return "%s v%d" % (nm, a)
        if op in (0x01, 0x04, 0x07): return "%s v%d, v%d" % (nm, a & 15, a >> 4)
        return "%s %s" % (nm, " ".join("%04x" % x for x in u))

def open_jar(path):
    """returns [(entry_name, bytes, [Dex...])]"""
    z = zipfile.ZipFile(path); out = []
    for i in z.infolist():
        if not (i.filename.startswith("classes") and i.filename.endswith(".dex")): continue
        d = z.read(i.filename); subs = []; off = 0
        while off < len(d):
            dx = Dex(d, off); subs.append(dx)
            if dx.ver != "041": break
            off += dx.file_size
        out.append((i.filename, d, subs))
    return out

def iter_methods(jar):
    for ent, d, subs in jar:
        for si, dx in enumerate(subs):
            for cname, cdo in dx.classes():
                for mi, acc, co in dx.methods_of(cdo):
                    yield ent, si, dx, cname, mi, co

def find_method(jar, cls, meth):
    r = []
    for ent, si, dx, cname, mi, co in iter_methods(jar):
        if cname == cls:
            full = dx.method(mi)
            nm = full.split("->", 1)[1]
            if nm == meth or nm.split("(")[0] == meth:
                r.append((ent, si, dx, full, co))
    return r

def dump(dx, co, out=sys.stdout):
    c = dx.code(co)
    print("  regs=%d ins=%d tries=%d insns=%d code_off=%d" % (c["regs"], c["ins"], c["tries"], c["n"], co), file=out)
    for pc, op, u in dx.insns(co):
        print("  %5d: %-60s %s" % (pc, dx.fmt(pc, op, u), "" if u is None else " ".join("%04x" % x for x in u)), file=out)

def main(a):
    jar = open_jar(a[1])
    if a[0] == "methods":
        for ent, si, dx, cname, mi, co in iter_methods(jar):
            if a[2] in cname: print(ent, si, dx.method(mi), "code" if co else "")
    elif a[0] == "dump":
        for ent, si, dx, full, co in find_method(jar, a[2], a[3]):
            print("%s[%d] %s" % (ent, si, full))
            if co: dump(dx, co)
    elif a[0] in ("calls", "strings"):
        for ent, si, dx, cname, mi, co in iter_methods(jar):
            if not co: continue
            for pc, op, u in dx.insns(co):
                if u is None: continue
                if a[0] == "calls" and (0x6e <= op <= 0x78) and a[2] in dx.method(u[1]):
                    print("%s[%d] %s @%d: %s" % (ent, si, dx.method(mi), pc, dx.fmt(pc, op, u)))
                if a[0] == "strings" and op == 0x1a and a[2] in dx.string(u[1]):
                    print("%s[%d] %s @%d: %s" % (ent, si, dx.method(mi), pc, dx.fmt(pc, op, u)))

if __name__ == "__main__":
    main(sys.argv[1:])
