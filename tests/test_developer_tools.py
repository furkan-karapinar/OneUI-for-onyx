import subprocess, sys, tempfile, unittest
from pathlib import Path

REPO=Path(__file__).resolve().parents[1]

class StagingTests(unittest.TestCase):
    def test_copy_idempotence_and_mismatch(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            system=root/"system"
            ext=root/"system_ext"
            product=root/"product"
            paths=[
                (system,"bin/"+n) for n in ("keystore2","secilc","vold","vdc")
            ]+[(system,"etc/init/hw/"+n) for n in ("init.usb.rc","init.usb.configfs.rc")]
            paths += [(ext,n) for n in (
                "priv-app/ims/ims.apk","lib64/libimscamera_jni.so","lib64/libimsmedia_jni.so",
                "framework/qti-telephony-utils.jar","framework/qti-telephony-hidl-wrapper.jar",
                "etc/permissions/qti_telephony_utils.xml","etc/permissions/qti_telephony_hidl_wrapper.xml")]
            paths += [(product,n) for n in ("framework/ims-ext-common.jar","etc/permissions/ims_ext_common.xml")]
            for base,name in paths:
                p=base/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(name.encode())
            stage=root/"stage"
            cmd=[sys.executable,str(REPO/"tools/stage_from_infinity.py"),
                 "--system",str(system),"--system-ext",str(ext),"--product",str(product),"--stage",str(stage)]
            first=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(first.returncode,0,first.stderr)
            self.assertFalse(stage.exists())
            for _ in range(2):
                result=subprocess.run(cmd+["--write"],capture_output=True,text=True)
                self.assertEqual(result.returncode,0,result.stderr)
            target=stage/"keystore2_infinityx"
            original=target.read_bytes()
            (system/"bin/keystore2").write_bytes(b"different donor")
            result=subprocess.run(cmd+["--write"],capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0)
            self.assertEqual(target.read_bytes(),original)

    def test_missing_inputs_are_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            result=subprocess.run([sys.executable,str(REPO/"tools/preflight.py"),
                "inputs","--root",temp],capture_output=True,text=True)
            self.assertEqual(result.returncode,1)
            self.assertIn("MISSING",result.stdout)
            self.assertIn("INCOMPLETE",result.stdout)

    def test_firmware_archive_mismatch_is_reported(self):
        import json
        with tempfile.TemporaryDirectory() as temp:
            item=json.loads((REPO/"docs/firmware-lock.json").read_text())["archives"][0]
            (Path(temp)/item["archive"]).write_bytes(b"not the pinned firmware")
            result=subprocess.run([sys.executable,str(REPO/"tools/preflight.py"),
                "archives","--root",temp],capture_output=True,text=True)
            self.assertEqual(result.returncode,1)
            self.assertIn("HASH MISMATCH",result.stdout)

if __name__=="__main__":unittest.main()
