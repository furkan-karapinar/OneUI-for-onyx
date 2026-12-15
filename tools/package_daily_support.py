"""Package the candidate support module using the separately built DeX helper."""
from pathlib import Path
import hashlib, sys, zipfile
repo=Path(__file__).resolve().parents[1]
binary=Path(sys.argv[1])
output=Path(sys.argv[2])
expected="0db200de460681ef1f4dbc044981d9950abdb95735d2d0fbb8c47dfa08b04efd"
if hashlib.sha256(binary.read_bytes()).hexdigest()!=expected:
    raise SystemExit("Helper differs from the tested binary. Review source and guards before updating.")
entries={}
for p in (repo/"tools/oneui_daily_support").iterdir():
    if p.is_file():entries[p.name]=p
for name in ("service.sh","checksums"):
    entries["retry/"+name]=repo/"tools/oneui_onyx_retry"/name
entries["sec_touchpad"]=binary
with zipfile.ZipFile(output,"x",compression=zipfile.ZIP_DEFLATED) as z:
    for name,path in sorted(entries.items()):
        info=zipfile.ZipInfo(name)
        info.external_attr=(0o100755 if name.endswith(".sh") or name=="sec_touchpad" else 0o100644)<<16
        z.writestr(info,path.read_bytes())
print(output)
