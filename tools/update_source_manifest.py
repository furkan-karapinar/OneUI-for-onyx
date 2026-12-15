"""Record hashes of Git-visible source files, excluding this manifest itself."""
import hashlib, json, subprocess
from pathlib import Path
repo=Path(__file__).resolve().parents[1]
names=subprocess.check_output(["git","-C",str(repo),"ls-files","--cached","--others","--exclude-standard","-z"])
records=[]
for name in sorted(set(names.decode().strip("\0").split("\0"))):
    if not name or name=="SOURCE_MANIFEST.json":continue
    path=repo/name
    if path.is_file() and not path.is_symlink():
        records.append({"path":name,"sha256":hashlib.sha256(path.read_bytes()).hexdigest()})
(repo/"SOURCE_MANIFEST.json").write_bytes((json.dumps(records,indent=2)+"\n").encode())
print("Recorded",len(records),"source files")
