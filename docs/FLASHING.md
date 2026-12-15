# Flashing a candidate and returning to the stock base

## Prerequisites

This procedure assumes a device that is already prepared as the project
baseline:

1. An **unlocked bootloader**. On a stock Xiaomi/POCO device, unlock the
   bootloader through the manufacturer's official process first. This
   project never relocks a bootloader and never modifies the boot chain.
2. **Infinity X 3.12 (onyx, Android 16) installed** as the working base,
   including its recovery. If the device still runs the stock OS, follow
   the official Infinity X onyx installation guide first, boot it once,
   and only then continue here.
3. **Root access with KernelSU** patched into the current `init_boot`
   image, so the read-only backup commands below can run.
4. The active slot must be the one you back up and overwrite consistently
   (the project device used `_b`).

This document records how candidate images produced by this repository were
installed on the project device (POCO F7 Global, onyx, running Infinity X
3.12 with KernelSU on `init_boot_b`, active slot `_b`) and how the device was
returned to the stock base. Device operations must stay within the owner's
authorization scope. Every step that writes, erases or formats is marked
[CONFIRM]. The boot chain (`boot`, `init_boot`, `recovery`, vendor, ODM) is
kept untouched in the normal port flow; the bootloader is never relocked.

The plan is based on device measurements from 2026-12-13. Virtual A/B is in
use and no logical partitions were seen on the `_a` slot. `super` is
11 811 160 064 B with the `qti_dynamic_partitions_b` group capped at
11 806 965 760 B. Verify the real layout on your device before flashing.

## 1. Prerequisites and computer-side backup

1. Current Android Platform Tools, a stable USB link and enough disk space.
   `adb devices -l` and `fastboot devices` must show one target device.
   Record byte sizes and SHA-256 of every candidate image.
2. While Android is running, check the active slot and snapshot state:

```text
adb shell getprop ro.boot.slot_suffix
adb shell "su -c 'snapshotctl dump'"
```

3. Back up seven partitions read-only with root before any write. Logical
   partitions live under `/dev/block/mapper`, physical ones under
   `/dev/block/by-name`. Verify symlinks point to real devices, not a
   snapshot layer.

```bash
set -euo pipefail
for part in system_b product_b system_ext_b vbmeta_b vbmeta_system_b boot_b init_boot_b; do
    case "$part" in
        system_b|product_b|system_ext_b) dir=/dev/block/mapper ;;
        *) dir=/dev/block/by-name ;;
    esac
    src="$dir/$part"
    size=$(adb shell -T "su -c 'blockdev --getsize64 $src'")
    adb shell -T "su -c 'dd if=$src bs=1048576'" > "$part.img.partial"
    test "$(wc -c < "$part.img.partial")" -eq "$size"
    remote_sum=$(adb shell -T "su -c 'sha256sum $src'")
    local_sum=$(sha256sum "$part.img.partial")
    test "${remote_sum%% *}" = "${local_sum%% *}"
    mv -- "$part.img.partial" "$part.img"
done
sha256sum -- *.img > SHA256SUMS
sha256sum -c SHA256SUMS
```

Every partition must match in byte count and SHA-256 between device and
computer. All seven files must report `OK`. Do not flash after a mismatch
or partial transfer. Keep a second copy of the verified backups. The
`init_boot_b.img` copy contains the current KernelSU patch; do not mix this
set with clean official images.

## 2. Flashing through fastbootd

### 2.1 Read-only checks

```text
adb reboot bootloader
fastboot devices
fastboot getvar product
fastboot getvar unlocked
fastboot getvar current-slot
fastboot getvar snapshot-update-status
```

Expected: `product: onyx`, `unlocked: yes`, `current-slot: b`,
`snapshot-update-status: none`. Stop if the lock state is locked or unclear.
Unlocking is outside this plan and erases data. If the status shows
`merging`, boot the stock base and let the OTA merge finish first.

### 2.3 Enter fastbootd and verify the target

```text
fastboot reboot fastboot
fastboot devices
fastboot getvar is-userspace
fastboot getvar current-slot
fastboot getvar snapshot-update-status
fastboot getvar is-logical:system_b
fastboot getvar is-logical:product_b
fastboot getvar is-logical:system_ext_b
fastboot getvar partition-size:system_b
fastboot getvar partition-size:product_b
fastboot getvar partition-size:system_ext_b
```

`is-userspace` and the three `is-logical` queries must return `yes`. Record
the three existing partition sizes for rollback. If you can read the sizes
and free group space, flash shrinking partitions first.

### [CONFIRM] 2.4 Write the three logical partitions

Run from the repository root, with separate confirmation for each target and
after each command's result is observed. `--slot=b` selects the slot
explicitly. Verify the order against the recorded old sizes.

```text
fastboot --slot=b flash system out/system.img
fastboot --slot=b flash product out/product.img
fastboot --slot=b flash system_ext out/system_ext.img
```

Modern AOSP fastboot grows or shrinks the logical partition to the image
size. `Resizing`, `Sending` and `Writing` stages appear. A large
`system.img` may be sent as multiple sparse chunks; every chunk must report
`OKAY`. On `FAILED`, stop, do not boot a partially written set, and record
the stage, target and error.

### [CONFIRM] 2.6 AVB decision and `vbmeta` (only if required)

Before flashing, run `avbtool info_image` on the original `vbmeta_b.img`
and `vbmeta_system_b.img` and record the flags and chain descriptors.
On this device the vbmeta chain needed verification, and the top-level
descriptor was flashed with disabled verification flags. The AOSP libavb
verifier ignores nonzero flags on a chained vbmeta header, so do not assume
a flags-carrying flash of `vbmeta_system_b` works. Verify the onyx AVB
chain yourself before relying on any variant.

```text
fastboot reboot bootloader
fastboot getvar unlocked
fastboot getvar current-slot
fastboot --disable-verity --disable-verification flash vbmeta_b backup/vbmeta_b.img
```

`OKAY` only proves the write succeeded. In the normal port flow, keep
`boot_b`, `init_boot_b`, `recovery_b`, vendor and ODM partitions untouched.

## [CONFIRM] 3. Format Data and first boot

Do not try the first One UI boot on existing Infinity X user data. Plan a
clean **Format Data** in recovery; it erases app data and `/data/media`
personal files. Back up personal files to a computer first. Never write
personal files to the device as part of this flow.

After explicit user confirmation, boot the verified Infinity X recovery,
use `Format Data` (or a confirmed equivalent that clears `/data/media`),
then `Reboot system`.

## 4. First boot and logs

Wait 10 minutes on the first attempt; observe up to 15 minutes while boot
is progressing. On repeated resets, panic or an identical repeating error,
go to recovery before the timer ends.

```text
adb devices -l
adb logcat -b all -v threadtime > first-boot-logcat.txt
adb shell getprop sys.boot_completed
adb shell getenforce
```

Bootloader fastboot has no portable pstore query. The standard route is a
read-only copy from recovery if its ADB shell works:

```text
adb shell ls -l /sys/fs/pstore
adb pull /sys/fs/pstore/console-ramoops-0 .
```

Use only the file names listed by the device. Separate early init, AVB or
kernel failures from `zygote`, `system_server` and SystemUI symptoms.

## 5. Returning to the stock base

### [CONFIRM] 5.1 Restore slot `b` from backups

Verify `sha256sum -c SHA256SUMS` on the computer set first, then re-verify
fastbootd, slot `b`, partition presence and `snapshot-update-status: none`.

```text
fastboot --slot=b flash system backup/system_b.img
fastboot --slot=b flash product backup/product_b.img
fastboot --slot=b flash system_ext backup/system_ext_b.img
```

### [CONFIRM] 5.2 Restore modified physical partitions

Only if they were actually modified. In the ordinary port attempt `boot_b`
and `init_boot_b` do not change. Chain-partition order: restore
`vbmeta_system_b` first, top-level `vbmeta_b` last, without adding
`--disable-verity` or `--disable-verification`.

```text
fastboot reboot bootloader
fastboot getvar current-slot
fastboot getvar unlocked
fastboot flash boot_b backup/boot_b.img
fastboot flash init_boot_b backup/init_boot_b.img
fastboot flash vbmeta_system_b backup/vbmeta_system_b.img
fastboot flash vbmeta_b backup/vbmeta_b.img
```

If the device does not boot `b` afterwards, `fastboot set_active b` and
`fastboot getvar current-slot` re-select and confirm the target. If One UI
created its own `/data`, another confirmed format is needed before the
stock base boots cleanly.

### [CONFIRM] 5.3 Official ZIP sideload through recovery

If raw backups are missing or repair fails, return with the verified
Infinity X 3.12 `onyx` full ZIP: recovery `Apply update` → `Apply from ADB`,
then:

```text
adb sideload "<verified Infinity X 3.12 onyx full ROM ZIP path>"
```

Verify completion on the recovery screen. Stop on a signature or wrong
device error. The official ZIP may overwrite the patched `init_boot`
image; validate the first successful boot as a clean stock ROM.

## 6. Worst case and risks

If recovery and fastbootd are both unavailable, verify bootloader access
and the official onyx recovery route. If the bootloader is the only
reachable mode, a model- and firmware-matching official rescue image or
package procedure is required; without one, authorized service is the
remaining path and data may be lost.

| Risk | To verify |
| --- | --- |
| Wrong target or locked bootloader | `onyx`, real `unlocked` state, slot `b`, bootloader vs fastbootd. |
| Virtual A/B and space | OTA status `none`, correct block sources for seven backups, free physical space, resizing order. |
| AVB and FBE | `vbmeta_b`/`vbmeta_system_b` chain, device reaction to top-level AVB flags, recovery format behavior, backup integrity. |
| Android 16 compatibility | onyx kernel EROFS `lz4hc` support, Samsung framework against the Infinity X vendor/VINTF, SELinux enforcing, KernelSU start. |
| Diagnostics | Post-format early ADB authorization, recovery shell access, usable ramoops records. |
| Rollback | Seven SHA-256 values, official full ZIP and recovery `onyx`/3.12 match, sideload result, slot and group layout. |
