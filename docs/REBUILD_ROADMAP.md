# From two firmware archives to a bootable candidate

This roadmap answers one question directly: a developer has cloned this
repository and downloaded the pinned Infinity X 3.12 and Samsung S23
SM-S911B EUX archives. What is the ordered path to a bootable One UI image
set for onyx, what can be done today with published sources, and which
pieces still require new work?

Follow [INPUTS.md](INPUTS.md) for donor identities and hash checks and
[BUILD_PIPELINE.md](BUILD_PIPELINE.md) for the working commands at each
stage. Follow [FLASHING.md](FLASHING.md) for device installation. This file
only orders the work and states what blocks what.

## The image production method in one paragraph

The port replaces three user partitions (`system`, `system_ext`,
`product`) of the Infinity X device tree with a One UI userland adapted to
the Infinity X vendor, kernel and boot chain. Images are generated offline
with erofs-utils (`mkfs.erofs -z lz4hc`) using the `file_contexts` and
`fs_config` metadata produced by `tools/unpack.sh`, so SELinux labels and
file capabilities are preserved; each image is verified with
`fsck.erofs` and a dynamic-partition size budget, then packaged in a fresh
timestamped directory with `SHA256SUMS` (`tools/repack_all.sh`,
`tools/image_output.sh`). The Infinity X `boot`, `init_boot` (KernelSU),
`recovery`, vendor and ODM parts stay in place, so the boot chain is not
modified. A support KernelSU module can carry selected runtime fixes
during experiments, while the module-free candidate bakes them directly
into `system.img`.

## What is already fully reproducible today

1. Download both pinned archives and verify them against
   [firmware-lock.json](firmware-lock.json) (`tools/preflight.py`).
2. Extract Samsung system/system_ext/product images
   (`xmos/oneui_extract.py`) and the Infinity X OTA payloads
   (`tools/payload_extract.py`).
3. Unpack EROFS images with preserved metadata (`tools/unpack.sh`) and
   verify uid/gid, modes, symlinks, SELinux labels and capabilities
   (`tools/meta_check.py`).
4. Stage the directly extractable Infinity X inputs
   (`tools/stage_from_infinity.py`).
5. Run the published patchers on compatible bases
   (`xmos/patch_services.py`, `xmos/patch_framework.py`,
   `xmos/patch_telephony.py`, `xmos/patch_edm.py`,
   `tools/patch_vibratorservice.py`, `xmos/patch_callaudio.py` and the
   other `patch_*.py` sources). Assertions failing on an incompatible
   input is expected, supported behavior.
6. Bake staged inputs into an offline build tree (`tools/rom_bake.sh`) and
   package candidate images (`tools/repack_all.sh`,
   `tools/image_output.sh`, `tools/size_check.py`).
7. Build the onyx power RRO (`tools/oneui_onyx_power/build.py`) and the
   DeX touchpad helper (`tools/oneui_dex_touchpad/sec_touchpad.c` with
   the NDK).

Steps 1–7 reproduce the toolchain and many individual artifacts, but they
do not yet reproduce the complete last-known-good image set. That gap is
exactly the missing-generator list below.

## The missing generators, in dependency order

Each entry names what blocks a clean full rebuild and what a completion
must deliver (hashes, a script writing only to project paths, and a
device validation record). See [REPRODUCIBILITY_GAPS.md](REPRODUCIBILITY_GAPS.md)
for the same list with acceptance rules.

1. **Final services patch chain** — the ordered sequence of services
   patches with their historical `--skip` selections. This blocks a
   reproducible `services.jar`, which is the core of call audio, media
   volume, Bluetooth, NFC startup and brightness behavior.
2. **SecSettings APK chain** — smali/resource modifications, repackaging
   and signature-block handling. Blocks the ported Settings that hides
   unsupported Samsung entries and enables battery health display.
3. **SystemUI patcher** — the flashlight level mapping and related
   changes. Blocks a reproducible SystemUI.
4. **InputReader patcher** — the onyx device-name mapping. Blocks the
   source-level reproduction of the DeX touchpad input path.
5. **SurfaceFlinger native patcher** — complete ELF patch recipe and
   input checks. Blocks the backlight/HWC display path reproduction.
6. **ixaudio launcher and audio client SO set** — the separate audioserver
   runner, its build command, and each SO's original source, patch method
   and matching hashes. Blocks the module-free audio path.
7. **SELinux policy chain** — the source policy and the final CIL merge
   recipe. Blocks an enforcing system that includes the project's rules
   without ad-hoc runtime injection.
8. **Overlay build automation** — cross-platform build commands for the
   IMS, NFC and power RROs. Blocks reproducible overlay APKs.
9. **DT2W packaging** — the automated APK build from
   `tools/xmos_dt2w`. Blocks a reproducible double-tap-to-wake helper.
10. **Generic vendor packager** — a metadata-preserving vendor tree
    script that adds the audio XML and the HWC backlight property.
    Blocks the vendor candidate path (`tools/build_audio_rom_candidate.sh`
    is the recorded session-pinned example of this work).
11. **Support module validation** — a fresh standalone boot and rollback
    check of the combined support module against a new candidate.
12. **Safe release defaults** — release-profile decisions for encryption,
    lock, authentication and network debugging. The test configuration
    intentionally disabled FBE and ADB authentication and must not ship.

## Recommended order of work

Work on one reproducible fix at a time, keeping the original files and a
rollback path:

1. Reproduce steps 1–7 above until everything green.
2. Take the last-known-good manifests (`reference-stage-manifest.json`,
   `reference-inputs.json`, the release `SHA256SUMS`) as the target
   inventory, and close the generators in the order above, starting with
   the services chain because most validated behavior depends on it. The
   services chain has its own recovery status and punch list in
   [SERVICES_CHAIN_RECOVERY.md](SERVICES_CHAIN_RECOVERY.md).
3. After each generator: record input model/build, tool versions, output
   hash, the validation device and functions, and the rollback method.
4. Bake a candidate only when a complete, hash-verified stage exists;
   keep `.incomplete` until the set is complete.
5. Validate on device against [TEST_MATRIX.md](TEST_MATRIX.md) before
   calling anything a daily-driver result. A filesystem check, a green CI
   run or a syntax pass is not a boot test.
