# Extraction, patch production and image preparation

This document describes local file production only. It contains no commands
for flashing partitions to a device, modifying the bootloader, recovery
operations or formatting data.

## A. Extracting Samsung images

oneui_extract.py can read a firmware ZIP, an AP tar.md5, super.img.lz4 or a
sparse/raw super.img. Only the system, system_ext and product outputs are
targeted.

```sh
. .venv/bin/activate
python xmos/oneui_extract.py local/downloads/samsung-firmware.zip local/extracted-samsung system system_ext product --sha
```

The file does not have to be named samsung-firmware.zip. Provide your own
actual file path. Inspect the output images and build your own hash record.
For reference checking, copy the correct file under the suggested_path names.

```sh
cp local/extracted-samsung/system.img local/inputs/samsung-system.img
cp local/extracted-samsung/system_ext.img local/inputs/samsung-system_ext.img
cp local/extracted-samsung/product.img local/inputs/samsung-product.img
sha256sum local/inputs/samsung-*.img > local/samsung-images.sha256
```

The patchers were written for specific builds and binary layouts. If the
Samsung model/build and reference hashes do not match, open a porting task
instead of proceeding directly.

## B. Extracting files from the Infinity X OTA

payload_extract.py handles only the full-OTA operations it supports.
REPLACE, REPLACE_BZ, REPLACE_XZ and ZERO are supported. It is not a general
extractor that applies every operation of an incremental OTA.

```sh
python tools/payload_extract.py local/downloads/infinityx-onyx-full-ota.zip system local/inputs/infinity-system.img
python tools/payload_extract.py local/downloads/infinityx-onyx-full-ota.zip system_ext local/inputs/infinity-system_ext.img
python tools/payload_extract.py local/downloads/infinityx-onyx-full-ota.zip vendor local/inputs/infinity-vendor.img
sha256sum local/inputs/infinity-*.img > local/infinity-images.sha256
```

You can also obtain the product file you need separately with the same
extractor. The example contains no extraction/modification of boot,
init_boot, modem or recovery.

The output may not be EROFS. In this work, some Infinity X system/system_ext
copies use a filesystem from the ext family. Do not feed an ext image to the
unpack.sh script as if it were EROFS. First determine its format with file
or by looking at the filesystem signature. Perform a read-only extraction
with a compatible ext reader. The ext metadata extraction path is not yet
fully automated in this repository.

## C. EROFS tree and metadata

unpack.sh runs as root and cleans the target extraction folder. For
ONEUI_WORK, choose a fresh directory reserved only for this project. Do not
pass your only firmware copy or a user folder as this path.

```sh
export ONEUI_WORK="$HOME/oneui-work"
sudo env ONEUI_WORK="$ONEUI_WORK" bash tools/unpack.sh system "$PWD/local/inputs/samsung-system.img"
sudo env ONEUI_WORK="$ONEUI_WORK" bash tools/unpack.sh system_ext "$PWD/local/inputs/samsung-system_ext.img"
sudo env ONEUI_WORK="$ONEUI_WORK" bash tools/unpack.sh product "$PWD/local/inputs/samsung-product.img"
```

For each partition, fs_config/file_contexts are generated under tree and
meta. In the system image the actual files may live in the system
subdirectory inside tree. In the product and system_ext images the root
layout is different. Preserve the layout the scripts expect.

```sh
sudo python tools/meta_check.py "$ONEUI_WORK/meta" system --root "$ONEUI_WORK/system"
```

In particular uid/gid, mode, symlink targets, security.selinux and
security.capability should be checked. Matching file names alone is not
sufficient.

Although an on-Android fsck.erofs lists an --xattrs option, it can still
return EOPNOTSUPP at the setxattr stage. Such a case was observed in this
project. Do not assume metadata was preserved just because the option
appears in the help. First verify label and capability preservation on a
small sample.

## D. How the patchers work

First inspect the classes and methods

```sh
python xmos/dextool.py methods local/work/services-base.jar AutomaticBrightnessController
python xmos/dextool.py dump local/work/services-base.jar 'Lcom/android/server/display/AutomaticBrightnessController;' onSensorChangedInternal
```

Use a separate working and output path for each patch. Do not overwrite the
input file. Record the hashes before and after patching.

The core services and framework patchers have sources, but all historical
--skip selections and the final-stage combination are a reproduction gap.
The commands below show the argument layout of the relevant tool. They do
not count as a production chain without a compatible base file and a test
plan.

```sh
python xmos/patch_services.py --active-stream-only local/work/services-base.jar local/work/active-stream local/stage/services-audio.jar
python xmos/patch_nfc_startup_trial.py local/work/services-supported-nfc-base.jar local/work/services-nfc.jar
python xmos/patch_brightness_clock.py local/work/services-supported-clock-base.jar local/work/services-clock.jar
python xmos/patch_telephony.py local/work/telephony-common-stock.jar local/work/telephony local/stage/telephony-common_patched.jar
python tools/patch_vibratorservice.py local/work/libvibratorservice-stock.so local/stage/libvibratorservice_xmos.so
python xmos/patch_edm.py local/work/libedmnativehelper-stock.so local/stage/libedmnativehelper_xmos.so
```

The clock patch looks for exactly the expected method layout and commands.
The NFC patch expects the previously added isXmosNfcPackage method.
Therefore do not try to apply these two patches to independent stock JARs.
A failed assertion or Unsupported input means the validation kicked in.
Removing the assertion is not a porting method.

tools/patch_vibratorservice.py calls nm and llvm-objdump.
Verify that these tools can read ARM64 ELF.
ARM64 BTI entries must be preserved.

## E. DeX virtual touchpad

```sh
export NDK="$ANDROID_HOME/ndk/28.2.13676358"
"$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android35-clang" -O2 tools/oneui_dex_touchpad/sec_touchpad.c -o local/stage/sec_touchpad
sha256sum local/stage/sec_touchpad
```

This command is a build example. A new compiler/flag combination is not
required to reproduce the historical helper's hash. Because the module
scripts check the known hash, they will not silently accept a helper with a
different hash. After verifying the source and behavior and testing, the
guard and manifest must be updated together.

Support ZIP producer

```sh
python tools/package_daily_support.py local/stage/sec_touchpad out/oneui_daily_support.zip
```

This tool accepts only the tested helper hash.
Stopping on a different build is the expected behavior.
Producing the ZIP does not mean this combined module was validated on a
device.

## F. Battery profile and overlays

For the Global model, power_profile.xml is taken from inside
FrameworkOverlayOnyxGL.apk. The other onyx overlay may contain 7550 mAh.
Select the Global 6500 mAh file with hash verification.
oneui_onyx_power/build.py locates the SDK via ANDROID_HOME or ANDROID_SDK_ROOT. An end-to-end Linux trial of this source update has not been done yet.

Builder example

```sh
python tools/oneui_onyx_power/build.py local/inputs/FrameworkOverlayOnyxGL.apk local/work/power-rro
```

Check the SDK tool versions and compare the produced binary XML against
the original Global input. Do not remove the entire Samsung overlay package
at once. That package also contains other screen and resource settings.

The sources for the NFC RRO and DT2W implementation are under
tools/xmos_nfc_rro and tools/xmos_dt2w. It requires aapt2, javac, d8,
zipalign and apksigner. Fully automated packaging commands have not been
added yet. Do not put your local test key into Git. Do not sign an APK that
requires a Samsung shared UID with an arbitrary key and try to install it
as the same package.

The builder expects ~/.android/debug.keystore for the test signature. If it
does not exist yet, create it only for local development purposes. Do not
overwrite an existing key.

```sh
mkdir -p "$HOME/.android"
if [ ! -f "$HOME/.android/debug.keystore" ]; then
  keytool -genkeypair -keystore "$HOME/.android/debug.keystore" -storepass android -keypass android -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 3650 -dname "CN=Android Debug,O=Android,C=US"
fi
```

This standard debug key is not a production signature. The private key file
does not go into Git and does not replace the Samsung platform key.

## G. Verifying the prepared stage

```sh
python tools/preflight.py stage --stage local/stage
```

This check tests for an exact match against the historical inventory.
When a new patch is produced, not matching the old hash is normal.
Create a separate manifest and test result for the new input.
Do not change the value in the old manifest without an explanation.

rom_bake.sh expects every replace/add input that is called directly.
The files selected by the loop under ixaudio/hw/ix are also required.
Putting only a few JAR files into the stage is not enough.

## H. Local image packaging

After the stage gaps are closed and the new input manifest is created, the
example skeleton

```sh
export ONEUI_WORK="$HOME/oneui-work"
export ONEUI_STAGE="$PWD/local/stage"
export ONEUI_OUT="$PWD/out/rom/images"
export ONEUI_BAKE="$PWD/tools/rom_bake.sh"
sudo env ONEUI_WORK="$ONEUI_WORK" ONEUI_STAGE="$ONEUI_STAGE" ONEUI_OUT="$ONEUI_OUT" ONEUI_BAKE="$ONEUI_BAKE" bash tools/repack_all.sh
```

This command does not complete missing preparation stages and does not
automatically reproduce every setting on the old development phone.
Selecting the relevant encryption/vold/secilc profile is additionally
required. The command in this document shows the default profile; it does
not replace the original flag set on the test phone.

The ONEUI_IXBT experiment must not be added to the daily profile. An attempt
to modify the Infinity X Bluetooth APEX directly failed. Do not enable
diagnostic flags such as ONEUI_IXPOL, ONEUI_FORCECOMPILE and ONEUI_XMLOG
without a reason.

repack_all.sh manages only the system, product and system_ext partitions.
The vendor audio XML and the HWC build.prop change must be prepared
separately in a metadata-preserving vendor tree. This repository does not
yet have a general vendor packager.

## I. Output acceptance

New images are kept in a YYYY-MM-DD_HH-MM_SS_name folder.
Previous packages are not overwritten.
The .incomplete marker remains on error or an incomplete transfer.
Once complete, SHA256SUMS is written.

```sh
fsck.erofs /path/to/candidate/system.img
fsck.erofs /path/to/candidate/vendor.img
fsck.erofs /path/to/candidate/product.img
fsck.erofs /path/to/candidate/system_ext.img
cd /path/to/candidate
sha256sum -c SHA256SUMS
```

size_check.py checks the total size against the fixed dynamic-partition
budget in the old working area. Do not accept it as valid in another setup.
First determine your own candidate's correct budget and its selected four
images.

The filesystem check, hash match and size check do not substitute a device
boot test. TEST_MATRIX.md is required for daily-use acceptance.
