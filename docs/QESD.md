# QESD development note

## Role of the service

QESD is part of the Qualcomm Enhanced SDK infrastructure. The examined system
app provides information to the Qualcomm vendor side by monitoring app
permissions, UID importance state, the location system setting, permission
changes and package removal.

The goal of this project is not a claimed performance gain.
The first concrete goal is to bind the missing system service correctly and to
terminate the continuous service discovery loop. Battery, FPS or location
accuracy improvements were not measured.

Official product information:
[Qualcomm Enhanced SDK](https://www.qualcomm.com/smartphones/products/qesdk).

## Donor inputs

- Infinity X system_ext/app/FrameworksUtilsSysService/FrameworksUtilsSysService.apk
- Infinity X system_ext/etc/vintf/manifest/vendor.qti.qesdsys.service.xml
- libqesdk_ndk_platform.qti.so, used when needed

The original app shares android.uid.system and depends on the Infinity X
platform signature. Because the Samsung platform signature is different,
installing the APK directly with the same shared UID does not work. General
signature checks were not loosened.

## Experiments performed

1. The original QesdkSysServiceImpl(Context) class was instantiated in a
   separate system-UID app_process process.
2. The original Binder interface was attempted to be registered without
   modification.
3. A VINTF declaration error was received.
4. The manifest was added to the file tree with a post-fs-data module.
5. A fresh vintf fm read saw the manifest, but servicemanager kept using the
   old cache.
6. After a single servicemanager restart attempt, the IQesdSys/default
   interface did actually register.
7. The same attempt left Android audio boot waiting. Therefore the service
   manager restart method was abandoned.
8. The module was disabled and the normal Android boot was restored.

In the normal boot with the module enabled, init logged about 1,332 retry
lines for QESD in roughly seven minutes. No user-visible functional loss or
battery impact was measured in that session. Therefore terminating the
continuous discovery loop remained the production goal.

## What production requires

- The VINTF manifest must be present in the image before servicemanager's
  first read.
- The custom permission definitions and receivers in the APK manifest must be
  examined.
- A production security design must be made for the trial host running with
  the system UID.
- Do not use the KernelSU domain as the security domain of a full production
  service.
- The original permission checks and Binder stability must be preserved.
- It must be verified that vendor clients not only bind but also get correct
  results from their actual calls.
- It must be shown that audio, NFC, network and boot all pass on the same
  candidate.

The code under tools/qesd_bridge_trial is the experiment source.
Copying the script and starting it automatically in production is not a
completed solution. Disabling VINTF checks or adding a service that returns
fake success does not meet the acceptance criterion of this work.
