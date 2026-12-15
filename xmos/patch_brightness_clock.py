"""Use Android uptime for light events consumed by the uptime-based controller."""
import hashlib, struct, sys, zipfile, zlib
from pathlib import Path
from dextool import open_jar, find_method

base, output = map(Path, sys.argv[1:])
if output.exists():
    raise SystemExit("Output already exists")
hits = find_method(open_jar(base),
    "Lcom/android/server/display/AutomaticBrightnessController;",
    "onSensorChangedInternal")
assert len(hits) == 1
name, sub, dx, _, off = hits[0]
assert sub == 0 and dx.ver == "039"
code = dx.code(off)
assert code["regs"] == 14 and code["n"] == 466
ops = {pc: (op, u) for pc, op, u in dx.insns(off)}
assert "NANOSECONDS" in dx.fmt(33, *ops[33])
assert "SensorEvent;->timestamp:J" in dx.fmt(35, *ops[35])
assert "toMillis(J)J" in dx.fmt(37, *ops[37])
assert ops[40][1] == (0x030b,) or list(ops[40][1]) == [0x030b]
ids = [i for i in range(dx.n_meth) if dx.method(i) == "Landroid/os/SystemClock;->uptimeMillis()J"]
assert len(ids) == 1
with zipfile.ZipFile(base) as src:
    data = bytearray(src.read(name))
    struct.pack_into("<8H", data, code["insns"]+33*2,
                     0, 0, 0, 0, 0x0071, ids[0], 0, 0x030b)
    data[12:32] = hashlib.sha1(data[32:]).digest()
    struct.pack_into("<I", data, 8, zlib.adler32(data[12:]))
    with zipfile.ZipFile(output, "x") as dst:
        for item in src.infolist():
            dst.writestr(item, data if item.filename == name else src.read(item))
print(output)
