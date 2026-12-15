"""Copy directly extractable Infinity X inputs into a local stage."""
import argparse, hashlib, json, shutil
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("--system",type=Path,required=True)
p.add_argument("--system-ext",type=Path,required=True)
p.add_argument("--product",type=Path,required=True)
p.add_argument("--stage",type=Path,required=True)
p.add_argument("--write",action="store_true",help="Copy files. Default only prints the plan.")
a=p.parse_args()
roots={"system":a.system.resolve(),"system_ext":a.system_ext.resolve(),"product":a.product.resolve()}
if not (roots["system"]/"bin/keystore2").exists() and (roots["system"]/"system/bin/keystore2").exists():
    roots["system"]/="system"
mapping=[]
for name in ("keystore2","secilc","vold","vdc"):
    mapping.append(("system","bin/"+name,name+"_infinityx"))
for name in ("init.usb.rc","init.usb.configfs.rc"):
    mapping.append(("system","etc/init/hw/"+name,name+"_infinityx"))
for path in ("priv-app/ims/ims.apk","lib64/libimscamera_jni.so","lib64/libimsmedia_jni.so",
             "framework/qti-telephony-utils.jar","framework/qti-telephony-hidl-wrapper.jar",
             "etc/permissions/qti_telephony_utils.xml","etc/permissions/qti_telephony_hidl_wrapper.xml"):
    mapping.append(("system_ext",path,"host/system_ext/"+path))
for path in ("framework/ims-ext-common.jar","etc/permissions/ims_ext_common.xml"):
    mapping.append(("product",path,"host/product/"+path))
stage=a.stage.resolve()
plan=[]
for group,source,target in mapping:
    root=roots[group]
    src=root/source
    if not src.is_file():raise SystemExit("Missing donor input "+str(src))
    if not src.resolve().is_relative_to(root):raise SystemExit("Input symlink escapes donor tree")
    dst=stage/target
    digest=hashlib.sha256(src.read_bytes()).hexdigest()
    if dst.exists():
        if not dst.is_file() or hashlib.sha256(dst.read_bytes()).hexdigest()!=digest:
            raise SystemExit("Refusing to overwrite differing stage file "+str(dst))
    plan.append((src,dst,{"source_group":group,"source_path":source,"stage_path":target,"sha256":digest}))
for src,dst,record in plan:
    print(record["source_group"],record["source_path"],"->",record["stage_path"])
if a.write:
    for src,dst,_ in plan:
        dst.parent.mkdir(parents=True,exist_ok=True)
        if not dst.exists():shutil.copyfile(src,dst)
    (stage/"infinity-copy-record.json").write_text(json.dumps([r for _,_,r in plan],indent=2)+"\n")
    print("Copied",len(plan),"direct inputs. Patched/generated inputs remain separate.")
else:print("Plan only. Add --write to copy these verified local files.")
