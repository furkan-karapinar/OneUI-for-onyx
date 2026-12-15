# Inputs, download sources and file layout

## Donor selection

| Input | Identity used in the project | Where to start |
| --- | --- | --- |
| Xiaomi/Qualcomm base | POCO F7 Global, onyx, Infinity X 3.12, Android 16 | [Infinity X onyx download page](https://projectinfinity-x.com/downloads/onyx) |
| Samsung user partition | SM-S911B EUX, One UI 8, S911BXXS9EZCI | Exact package ID and download page below |
| SDK and NDK | API 36, Build Tools 36.0.0, NDK 28.2.13676358 | [Android Developers](https://developer.android.com/studio) |
| Smali tools | smali and baksmali 2.5.2 | [Original smali project](https://github.com/JesusFreke/smali) |
| EROFS tools | Linux build preserving metadata | Distribution package or [erofs-utils source](https://github.com/erofs/erofs-utils) |

## Exact archives

| Role | File used |
| --- | --- |
| Infinity X base | Project_Infinity-X-3.12-onyx-22.08.2026-GAPPS-OFFICIAL.zip |
| Samsung donor | SAMFW.COM_SM-S911B_EUX_S911BXXS9EZCI_fac.zip |

The Samsung package is the EUX European package for the Galaxy S23
SM-S911B.
AP/PDA is S911BXXS9EZCI, CSC is S911BOXM9EZCI and the CSC family is
OXM.
Verified in the local archive against the AP and CSC tar file names.
The One UI version used is 8 and the Android version is 16.

The Infinity X base is the 3.12 OFFICIAL GAPPS Android 16 release for
onyx.
The archive date is 22 August 2026. The build-property record contains
BP4A.251205.006, incremental 1787418908 and security patch
2026-08-01. Use this fixed identity instead of "latest Android 16".

Download entries

- [Infinity X full archive](https://sourceforge.net/projects/infinity-x/files/onyx/16/gapps/Project_Infinity-X-3.12-onyx-22.08.2026-GAPPS-OFFICIAL.zip/download)
- [Infinity X Android 16 onyx file list](https://sourceforge.net/projects/infinity-x/files/onyx/16/gapps/)
- [Samsung SM-S911B EUX S911BXXS9EZCI page](https://samfw.com/firmware/SM-S911B/EUX/S911BXXS9EZCI)

The Samsung link is a third-party distribution page.
No direct ZIP link was recorded. The site may require an interactive
download.
The repository does not host these firmware files.
Do not treat the Samsung Open Source portal as the same thing as the
end-user firmware archive.

[firmware-lock.json](firmware-lock.json) contains the size and
SHA-256 values of the original local ZIP files.
The download page showing the same file name does not prove hash
equality.
After downloading, keep the files under local/downloads with the
specified names.

```sh
python tools/preflight.py archives --root local/downloads
```

This command does not run, extract or flash any firmware.
It reports a missing archive or one whose hash differs.
Also validate the extracted images separately afterwards with
reference-inputs.json.

## Local folder layout

```text
OneUI-for-onyx/
  .venv/
  local/
    downloads/        original firmware archives
    inputs/           extracted and named images
    stage/            prepared APK/JAR/SO/XML and helper files
    work/             patcher working outputs
  out/
    rom/images/       dated image candidates
  docs/
    reference-inputs.json
    reference-stage-manifest.json
```

The image production tree is also kept on the Linux disk. For example
ONEUI_WORK=/home/developer/oneui-work.
State the home path given to the script that runs as root explicitly.
The HOME value changing after sudo may cause the wrong source tree to
be used.

## Reference hash files

[reference-inputs.json](reference-inputs.json) contains the size and
SHA-256 value of the nine significant files present in the development
workspace.
The hash of the firmware ZIP is not the same as the hash of the
system.img extracted from the ZIP.
The values in this manifest belong to the specified extracted files
and intermediate outputs.

```sh
python tools/preflight.py inputs --root .
```

The scripts search for the suggested_path paths in the manifest. If a
file is missing or has a different hash, it stops with an INCOMPLETE
result.
Inputs such as runtime services and the power RRO are not downloaded
original firmware, they are project outputs. These are not produced
automatically once the firmware is downloaded.

[reference-stage-manifest.json](reference-stage-manifest.json) is the
212-file inventory of the historical stage-reconciled tree.
This number can be verified with a script.
It also contains optional experiment inputs.
Therefore this file does not mean all inputs will be used in the same
build, and on its own it is not the build recipe of the daily
candidate.

```sh
python tools/preflight.py stage --stage local/stage
```

## Significant files extracted directly from the donor

| Stage path or group | Source in the donor | Action |
| --- | --- | --- |
| host/system_ext/priv-app/ims/ims.apk | Infinity X system_ext | Extract preserving the same structure |
| host/system_ext/lib64/libimscamera_jni.so | Infinity X system_ext | Extract |
| host/system_ext/lib64/libimsmedia_jni.so | Infinity X system_ext | Extract |
| host/system_ext/framework/qti-telephony-utils.jar | Infinity X system_ext | Extract |
| host/system_ext/framework/qti-telephony-hidl-wrapper.jar | Infinity X system_ext | Extract |
| host/system_ext/etc/permissions/qti_telephony_utils.xml | Infinity X system_ext | Extract |
| host/system_ext/etc/permissions/qti_telephony_hidl_wrapper.xml | Infinity X system_ext | Extract |
| host/product/framework/ims-ext-common.jar | Infinity X product | Extract |
| host/product/etc/permissions/ims_ext_common.xml | Infinity X product | Extract |
| keystore2_infinityx | Infinity X system/bin/keystore2 | Extract and use the stage name |
| secilc_infinityx | Infinity X system/bin/secilc | Extract and rename |
| vold_infinityx, vdc_infinityx | Infinity X system/bin | May be needed depending on the chosen profile |
| init.usb.rc_infinityx | Infinity X system/etc/init/hw/init.usb.rc | Extract |
| init.usb.configfs.rc_infinityx | Infinity X system/etc/init/hw/init.usb.configfs.rc | Extract |
| ixCarrierConfig.apk | Infinity X CarrierConfig package | Verify the actual package path in the extracted tree |
| ix_bt.capex | Infinity X Bluetooth APEX package | Failed experiment input, do not add to the daily profile |

## Significant files produced in the project

| Output | Source and tool | Reproduction status |
| --- | --- | --- |
| services_patched.jar | Samsung services.jar and patch_services.py | Source exists, the recipe for all historical selections must be completed |
| Latest runtime services.jar | Previous successful services, active-stream, NFC and clock patches | The clock patch does not apply to the stock file on its own |
| framework_patched.jar | Samsung framework.jar and patch_framework.py | Basic source exists |
| ixaudio/trial.jar | Later audio/DeX edits on top of the framework | The additional production chain must be completed |
| telephony-common_patched.jar | Samsung JAR and patch_telephony.py | Source exists, verify the final SIM capacity state |
| libvibratorservice_xmos.so | Samsung SO and tools/patch_vibratorservice.py | Source exists, the ELF layout must be verified |
| libedmnativehelper_xmos.so | Samsung SO and xmos/patch_edm.py | Source exists |
| SecSettings_xmos.apk | Samsung SecSettings.apk | The full APK production and signature-block chain must be completed |
| SystemUI_xmos.apk | Samsung SystemUI.apk | There is no full producer yet for the flashlight change |
| libinputreader_xmos.so | Samsung libinputreader.so | The producer of the DeX name mapping patch is missing |
| surfaceflinger_patched | Samsung surfaceflinger | The full production recipe is missing |
| libaudio*_xmos.so | Samsung client/Infinity X audio adaptation | A fully matching set and production chain are required |
| ixaudio/launch | Separate Infinity X audioserver runner | Source/build chain missing |
| ixaudio/hw/ix/* | Infinity X audioserver and dependencies | The full set of files in the inventory is required |
| ixaudio/extn/* | Infinity X vendor extension and init recipe | Must be extracted from the same donor |
| plat_sepolicy_xmos.cil | Merged policy and patch rules | The final policy chain must be completed |
| OnyxPower.apk | Global onyx FrameworkOverlayOnyxGL.apk and oneui_onyx_power/build.py | Source exists, the SDK path was made portable, the Linux end-to-end trial is open |
| sec_touchpad | tools/oneui_dex_touchpad/sec_touchpad.c | Can be compiled with the NDK, hash protection should be reviewed |
| XmosDt2w.apk | Java and manifest under tools/xmos_dt2w | Sources exist, packaging automation missing |
| XmosNfcOverlay.apk | tools/xmos_nfc_rro sources | Sources exist, packaging automation missing |
| XmosImsOverlay.apk | IMS source overlay | The full production recipe is missing |

The exact names, sizes and reference hashes of the other files are in
the JSON inventories.
Adjusting a file name to fit in, or renaming an arbitrary APK, does
not resolve a hash mismatch.
