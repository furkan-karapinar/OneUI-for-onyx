# Architecture and tested device state

## Operating method

The port grafts the Samsung One UI 8 userland onto the Infinity X 3.12
device and vendor tree. The Infinity X kernel, vendor, boot chain,
recovery and modem/RIL stay in place. The port replaces three user
partitions (`system`, `system_ext`, `product`) with adapted Samsung
content, adds matching client-side libraries and a small set of
properties, and treats SELinux enforcing as the design goal rather than
disabling it.

Two operating stages exist in the project history:

1. **ROM stage (current).** Patched content is baked into offline-built
   EROFS images and written to the dynamic partitions with fastbootd.
   Runtime experiments are carried by separate KernelSU support modules;
   the module-free candidate bakes the fixes directly into the images.
   See [REBUILD_ROADMAP.md](REBUILD_ROADMAP.md) and [FLASHING.md](FLASHING.md).
2. **Takeover stage (historical).** One UI was staged over a running
   Infinity X host from the device's own data partition, which made
   iteration fast and rollback a plain reboot. Its scripts are private
   working-copy content and are not part of this repository; the fixes
   proven in that stage were folded into the patch sources and the ROM
   stage.

## Architecture

| Layer | Used source | Adaptation approach |
| --- | --- | --- |
| Device and vendor base | Infinity X onyx | Qualcomm/Xiaomi services matching the hardware are kept |
| Android interface | Samsung One UI 8 SM-S911B | Framework, SystemUI and Settings are adapted |
| Audio | Samsung clients and Infinity X audio server/HAL | Matching client transformation libraries and vendor extension |
| Mobile network | Infinity X Qualcomm modem/RIL | Shift from the Samsung Seh SIM path to the standard Android radio.sim path |
| NFC | NXP vendor and standard Android NFC | Removing the Samsung OEM extension expectation |
| Brightness | Samsung target calculation and Xiaomi Composer | HWC direct backlight path |
| DeX control | Samsung SystemUI/InputReader | onyx touch name mapping and a virtual sec_touchpad |
| Battery info | Xiaomi sysfs | Narrow read permission and Samsung Settings adaptation |
| Consumption estimate | Android power_profile | Selecting the global onyx 6500 mAh, 2+3+2+1 profile |
| QESD | Qualcomm vendor client | Binding into the Infinity X system service, production integration open |

This work does not add all hardware features of the Samsung phone to onyx in
software. Hardware differences such as the telephoto camera, eSIM or native
wired video output must be evaluated separately.

## Latest verified fixes

- The old crackling issue for media, notification, ring and system sound was
  resolved. The Infinity X audioserver and the matching client libraries are
  required together.
- Two-way call audio over the earpiece, speaker and Bluetooth was verified.
- Audio routing after a Bluetooth connection, automatic reconnection and
  volume were tested.
- Media control in a browser and control by the real Android MediaSession
  owner app are not the same test.
- During an internet outage, restricted_networking_mode=1 and UID
  restrictions were found. Once this setting was corrected, Wi-Fi and LTE
  access were verified.
- For SIM contacts, the sim2_db_ready marker of the correct slot and a
  reload of Samsung Contacts were required. The RIL initPB property alone
  was not sufficient.
- The NFC service is open and a physical tag could previously be read.
- When the DeX virtual mouse device was created, the cursor, touch and
  two-finger scrolling were verified by the user.
- Manual brightness was fixed with the HWC property. Brightness after AOD
  and after wake-up was also verified.
- The camera foreground-service error on the in-call screen was resolved in
  a real call once the CAMERA runtime permission requested by the app was
  granted.
- Battery health and cycle information was read from the Xiaomi nodes.

## Modules that are not meant to be used together

The folders under tools/oneui_* contain experiments from different stages.
They are not a single bulk installation list.

oneui_active_stream_trial is the trial module that mounts over the old
services.jar and the audio XML. If the new image already embeds the same
fixes, it may trip the old base hash guard. Do not remove the guard.

oneui_backlight_trial applies the Xiaomi property before Composer is
installed. If the property is also embedded in the vendor build.prop, this
module may become unnecessary. Verify this on a candidate boot.

oneui_onyx_power is a historical overlay trial. If it is already part of the
same RRO product image, do not use a copy that binds it again.

oneui_daily_support is a merged source created to support the image
candidate. Important parts of the operations inside it were tested
individually; the boot of the merged module with the new image has not yet
been verified.

The QESD module is not a production component and must be kept off.

## Isolate where a change lives

| Change | Location | Expected to be carried by the new image alone |
| --- | --- | --- |
| services.jar, native libraries | Image or temporary bind mount | Verify with the hash which path is active |
| Onyx power RRO | Product or overlay trial | Yes, if it landed inside the new product |
| HWC backlight property | Root module or vendor build.prop | Yes, if the native property was added to the candidate |
| SIM contacts ready marker | SettingsProvider global data | No, it must additionally be published for the correct slot |
| Restricted networking setting | SettingsProvider global data | No, it is affected by the existing user state |
| Galaxy Store user-side disable | Package manager user state | No |
| Camera runtime permission | Package manager permission state | The permission XML and upgrade behavior must be tested separately |
| Quick Share folder ownership | User data owned by the app | No, the old UID changes from device to device |

For Quick Share, a two-folder permission granted on one development device
cannot be used as a blanket ownership-repair authority over the user data of
other devices. Do not copy the fixed UID to another phone.

## Image candidate and reproduction

From read-only copies of the working installation in the development
session, system, vendor and product candidates were produced and passed
fsck.erofs checks. The transfer to the computer was not completed because
the USB connection dropped. The package did not pass a boot test and is not
a stable release.

This live-copy route does not constitute a full recipe for production from
clean donors. Local user settings and runtime permissions are not inside
the file tree and must be handled separately.

The services_patched.jar in the reference stage file is not the same file as
the latest runtime JAR. The reference-inputs.json runtime-services record
includes the latest clock patch. Do not assume from the old stage that the
latest fix is already embedded.

## Suggested order for a first contribution

1. Verify the preflight and firmware identities.
2. Complete the generators in the REPRODUCIBILITY_GAPS.md list.
3. For each output, produce a record of the input, patch version, command
   and SHA-256.
4. Identify the conflicting modules and pin the dependencies of a single
   candidate.
5. Close out the camera/video, IMS and long idle tests.
6. Publish the integrity information of the image set that passed the boot
   test.

The next developer must not assume that the same result carries over
automatically to a new donor just because the existing tests passed.
