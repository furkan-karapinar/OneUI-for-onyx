"""Build a single-resource RRO using the tested Global onyx binary XML."""
from pathlib import Path
import hashlib, os, subprocess, sys, zipfile

src, out = map(lambda s: Path(s).resolve(), sys.argv[1:3])
if hashlib.sha256(src.read_bytes()).hexdigest() != "a783cb829c2d6862b09d65d0f1e05e06f94c387650043212d37b5b3a1c684ee6":
    raise SystemExit("Unknown onyx Global overlay")
module = Path(__file__).resolve().parent
sdk = Path(os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT") or (str(Path(os.environ["LOCALAPPDATA"]) / "Android/Sdk") if os.name == "nt" else str(Path.home() / "Android/Sdk")))
tools = sdk / "build-tools/36.0.0"
out.mkdir(parents=True, exist_ok=False)
os.chdir(out)
name = "res/xml/power_profile.xml"
Path(name).parent.mkdir(parents=True)
Path(name).write_text("<device/>")
Path("AndroidManifest.xml").write_text('''<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="org.oneui.onyx.power" android:versionCode="1">
<uses-sdk android:minSdkVersion="36" android:targetSdkVersion="36"/>
<overlay android:targetPackage="android" android:isStatic="true" android:priority="90"/>
<application android:hasCode="false"/>
</manifest>''')
def run(tool,*args):
    tool = tool if os.name == "nt" else tool.removesuffix(".exe").removesuffix(".bat")
    subprocess.run([tools/tool,*args],check=True)
run("aapt2.exe","compile","--dir","res","-o","res.zip")
run("aapt2.exe","link","-I",sdk/"platforms/android-36/android.jar","--manifest","AndroidManifest.xml","-o","base.apk","res.zip")
with zipfile.ZipFile(src) as z:
    profile = z.read(name)
with zipfile.ZipFile("base.apk") as z, zipfile.ZipFile("unsigned.apk","w") as w:
    for info in z.infolist():
        w.writestr(info, profile if info.filename == name else z.read(info))
run("zipalign.exe","4","unsigned.apk","aligned.apk")
run("apksigner.bat","sign","--ks",Path.home()/".android/debug.keystore","--ks-pass","pass:android","--out","OnyxPower.apk","aligned.apk")
run("apksigner.bat","verify","OnyxPower.apk")
with zipfile.ZipFile("OnyxPower.apk") as z:
    if z.read(name) != profile:
        raise SystemExit("Profile mismatch")
manifest = [
    "79a7a9d472601fe3929be23cb6da209e83a5ecb1631ed77a234b56d31bf043bc  /product/overlay/framework-res__dm1qxxx__auto_generated_rro_product.apk",
    f"{hashlib.sha256(src.read_bytes()).hexdigest()}  /vendor/overlay/FrameworkOverlayOnyxGL.apk"
]
for f in ("module.prop", "post-fs-data.sh", "service.sh", "extra/OnyxPower.apk"):
    local = Path("OnyxPower.apk") if f.startswith("extra/") else module/f
    manifest.append(f"{hashlib.sha256(local.read_bytes()).hexdigest()}  {f}")
Path("checksums").write_bytes(("\n".join(manifest)+"\n").encode())
