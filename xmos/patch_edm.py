#!/usr/bin/env python3
"""Make Samsung's Knox MDM checks in libedmnativehelper.so answer at once.

The One UI port has no 'edmnativehelper' service, so each check waited ~5 s for
it in getService(): Open Camera took ~5 s to switch cameras (2026-12-13).
No MDM policy is ever set on this phone, so every check gets the answer it
gives with no policy: allowed / enabled, not whitelisted, no-op logging.
Usage: patch_edm.py in.so out.so
"""
import struct, sys
from elftools.elf.elffile import ELFFile

# bti c first: the lib is BTI-guarded, a function that does not start with a
# landing pad dies with SIGILL when called through a pointer (2026-12-13).
RET1 = struct.pack("<III", 0xD503245F, 0x52800020, 0xD65F03C0)  # bti c; mov w0,#1; ret
RET0 = struct.pack("<III", 0xD503245F, 0x52800000, 0xD65F03C0)  # bti c; mov w0,#0; ret
WANT = {
    "isCameraEnabled": RET1, "isMicrophoneEnabled": RET1, "isAudioRecordAllowed": RET1,
    "isVideoRecordAllowed": RET1, "isScreenCaptureEnabled": RET1, "isIrisCameraEnabled": RET1,
    "isHIDProfileEnabled": RET1, "isAVRCPProfileEnabled": RET1, "isBTOutgoingCallEnabled": RET1,
    "isPackageInAvrWhitelist": RET0, "isFaceRecognitionAllowedEvenCameraBlocked": RET0,
    "sendIntent": RET0, "nativeLoggerEvent": RET0, "nativeLoggerEventAsUser": RET0,
}
src, dst = sys.argv[1], sys.argv[2]
data = bytearray(open(src, "rb").read())
elf = ELFFile(open(src, "rb"))
text = elf.get_section_by_name(".text")
done = set()
for s in elf.get_section_by_name(".dynsym").iter_symbols():
    if "15EDMNativeHelper" not in s.name or not s["st_value"]:
        continue
    for name, code in WANT.items():
        if f"{len(name)}{name}E" in s.name:
            va = s["st_value"]
            off = va - text["sh_addr"] + text["sh_offset"]
            data[off:off + len(code)] = code
            done.add(name)
            print(f"{name} @ {va:#x}")
# Do NOT null out android::getService() itself: other users of the lib then
# dereferenced the null and the guest died at boot (2026-12-13, failsafe return).
missing = set(WANT) - done
if missing:
    sys.exit(f"not found: {sorted(missing)}")
open(dst, "wb").write(data)
