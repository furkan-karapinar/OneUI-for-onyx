"""Rewrite One UI's /system/cameradata/camera-feature.xml for the Xiaomi sensors.

Samsung's camera app takes its picture sizes from this S23 table (4000x3000,
50 MP 8160x6120, ...) and refuses to start a session when the camera HAL does not
list the size ("picture size is not supported - 4000x3000", forty-fourth
takeover, 2026-12-12). Each S23 size becomes the nearest JPEG size of the same
aspect that the POCO F7 HAL lists and the app knows (see the tables).
Usage: python -P patch_camfeature.py <stock xml> <out xml>
"""
import re, sys

# Only sizes that are both listed by the Xiaomi HAL as JPEG outputs and known
# to the app's Resolution enum work: 4096x3072 is not in that enum and the app
# crashed ("getResolution : argument is invalid - -1", forty-fifth takeover).
# Back 4:3 therefore tops out at 2880x2160 for now.
BACK = {"4000x3000": "2880x2160", "4000x2252": "3840x2160", "4000x1848": "2336x1080",
        "4000x1716": "2336x1080", "2992x2992": "2448x2448", "8160x6120": "2880x2160",
        "8160x4592": "3840x2160", "8160x3768": "2336x1080", "6112x6112": "2448x2448",
        "3392x2544": "2880x2160", "3392x1908": "2560x1440", "3392x1564": "2336x1080",
        "2544x2544": "2448x2448"}
FRONT = {"4000x3000": "2592x1944", "4000x2252": "2592x1458", "4000x1848": "2336x1080",
         "4000x1716": "2336x1080", "2992x2992": "2592x1944", "3392x2544": "2592x1944",
         "3392x1908": "2592x1458", "3392x1564": "2336x1080", "2544x2544": "2592x1944"}

src, out = sys.argv[1], sys.argv[2]
lines = open(src, encoding="utf-8").read().split("\n")
n = 0
for i, l in enumerate(lines):
    table = FRONT if "FRONT" in l.upper() else BACK
    new = re.sub(r"\b\d{3,5}x\d{3,5}\b", lambda m: table.get(m.group(0), m.group(0)), l)
    if new != l: n += 1; lines[i] = new
open(out, "w", encoding="utf-8", newline="\n").write("\n".join(lines))
print("camera-feature.xml lines rewritten:", n)
