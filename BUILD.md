# Building and reproducing

These scripts are a developer source snapshot. They do not download a complete
firmware toolchain or provide a one-command flashable ROM.

## Required local inputs

- Matching One UI 8 donor firmware for SM-S911B.
- Matching Infinity X 3.12 Android 16 onyx firmware.
- A Linux build filesystem preserving ownership, SELinux extended attributes and
  security capabilities.
- erofs-utils, attr tools, Python 3, a JDK, Android SDK build tools and the Android
  NDK for the virtual touchpad helper.
- Locally generated staged APKs, JARs, native libraries and metadata expected by
  `tools/rom_bake.sh`.

Firmware and generated artifacts must remain outside Git.

## Approach

1. Record checksums of every donor image and staged input.
2. Inspect the relevant patcher's usage and exact base checks before running it.
   Patchers target specific binary layouts and are not generic Android fixes.
3. Build staged outputs in a new directory.
4. Apply changes to offline copies with `rom_bake.sh` and the repack scripts.
5. Produce each image set inside a new
   `YYYY-MM-DD_HH-MM_SS_name` directory using `image_output.sh`.
6. Verify filesystem integrity, image sizes, file content hashes, metadata and
   feature behavior. Publish checksums and the test matrix with any candidate.

Do not treat an integrity check as a successful device boot.

## Important missing inputs

The internal staged firmware and its per-device build-input manifest are
intentionally omitted. You must supply and verify your own matching inputs.
The snapshot does not yet contain all generators for the staged settings,
framework and native artifacts. See `rom_bake.sh` for the required filenames.

## Tested patch examples

Inspect a JAR with

```sh
python3 xmos/dextool.py methods /path/to/services.jar AutomaticBrightnessController
```

Apply the clock patch to its supported base with

```sh
python3 xmos/patch_brightness_clock.py /path/to/matching-services.jar /path/to/new-services.jar
```

The output path must be new. Retain the original base and its checksum.

The power RRO builder currently expects Windows Android SDK paths and the tested
Global onyx resource APK. Port its SDK discovery before using it on Linux.

## Test modules

Modules reference generated binary inputs that are not in Git. Reconstruct and
verify those inputs before packaging. Preserve the safeguards and disable
experiments that have failed boot verification.

The QESD host is diagnostic only. The virtual touchpad helper is project source
and can be compiled using an aarch64 Android NDK compiler.
