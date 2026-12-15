"""Download the pinned upstream smali tools. Does not download firmware."""
import argparse, hashlib, json, os, tempfile, urllib.request
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("--destination",type=Path,default=Path.home()/"tools/smali")
a=p.parse_args()
a.destination.mkdir(parents=True,exist_ok=True)
records=[]
for name in ("smali-2.5.2.jar","baksmali-2.5.2.jar"):
    target=a.destination/name
    url="https://bitbucket.org/JesusFreke/smali/downloads/"+name
    if not target.exists():
        fd,tmp=tempfile.mkstemp(prefix=name+".",suffix=".partial",dir=a.destination)
        try:
            with os.fdopen(fd,"wb") as out,urllib.request.urlopen(url,timeout=60) as response:
                size=0
                while data:=response.read(1024*1024):
                    size+=len(data)
                    if size>32*1024*1024:raise ValueError("Unexpected download size")
                    out.write(data)
            if Path(tmp).read_bytes()[:2]!=b"PK":raise ValueError("Response is not a JAR")
            if target.exists():raise FileExistsError(target)
            os.replace(tmp,target)
        finally:
            if Path(tmp).exists():Path(tmp).unlink()
    records.append({"file":name,"url":url,"sha256":hashlib.sha256(target.read_bytes()).hexdigest()})
(a.destination/"download-record.json").write_text(json.dumps(records,indent=2)+"\n")
print("Downloaded or retained pinned tools. Hashes are local observations, not upstream attestations.")
