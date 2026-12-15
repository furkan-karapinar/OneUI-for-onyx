"""Read-only environment and reference-input checks. Never contacts a phone."""
import argparse, hashlib, importlib.util, json, os, platform, shutil, sys
from pathlib import Path
repo=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("check",choices=("tools","inputs","stage","archives"))
p.add_argument("--root",type=Path,default=repo)
p.add_argument("--stage",type=Path)
a=p.parse_args()
failures=[]
if a.check=="tools":
    print("Python",platform.python_version())
    if sys.version_info<(3,10):failures.append("Python >=3.10 required")
    for name in ("bash","java","git","mkfs.erofs","fsck.erofs","getfattr","setfattr"):
        found=shutil.which(name)
        print(name,found or "MISSING")
        if not found:failures.append(name)
    for module in ("lz4","elftools"):
        present=importlib.util.find_spec(module) is not None
        print(module,"OK" if present else "MISSING")
        if not present:failures.append(module)
    smali=Path(os.environ.get("SMALI_DIR",Path.home()/"tools/smali"))
    for name in ("smali-2.5.2.jar","baksmali-2.5.2.jar"):
        f=smali/name
        print(name,"OK" if f.is_file() else "MISSING")
        if not f.is_file():failures.append(str(f))
    if platform.system()!="Linux":
        print("Image unpack/repack requires the documented Linux environment.")
else:
    if a.check=="stage":
        if not a.stage:p.error("--stage is required")
        entries=json.loads((repo/"docs/reference-stage-manifest.json").read_text())["files"]
        base=a.stage
    elif a.check=="archives":
        entries=json.loads((repo/"docs/firmware-lock.json").read_text())["archives"]
        base=a.root
    else:
        entries=json.loads((repo/"docs/reference-inputs.json").read_text())["files"]
        base=a.root
    for entry in entries:
        rel=entry["path"] if a.check=="stage" else entry["archive"] if a.check=="archives" else entry["suggested_path"]
        target=base/rel
        if not target.is_file():
            failures.append("MISSING "+rel)
            continue
        h=hashlib.sha256()
        with target.open("rb") as stream:
            for block in iter(lambda:stream.read(8*1024*1024),b""):h.update(block)
        if h.hexdigest()!=entry["sha256"]:failures.append("HASH MISMATCH "+rel)
    print("Checked",len(entries),"reference entries")
for failure in failures:print(failure)
print("PASS" if not failures else f"INCOMPLETE ({len(failures)} findings)")
sys.exit(0 if not failures else 1)
