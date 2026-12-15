# Build documentation

Read the [developer documentation index](docs/INDEX.md) first. The visual
project overview is [docs/OVERVIEW.md](docs/OVERVIEW.md); the tool
inventory is [docs/TOOLS_REFERENCE.md](docs/TOOLS_REFERENCE.md).

- [Host setup and pinned tools](docs/GETTING_STARTED.md)
- [Firmware inputs, download entry points and reference hashes](docs/INPUTS.md)
- [Extraction, staging, patching and image packaging](docs/BUILD_PIPELINE.md)
- [From two firmwares to a bootable candidate](docs/REBUILD_ROADMAP.md)
- [Installing a candidate and returning to the stock base](docs/FLASHING.md)
- [Current architecture and tested device state](docs/HANDOVER.md)
- [Generalized porting methodology](docs/PORTING_METHODOLOGY.md)
- [HAL and service adaptation case studies](docs/HAL_ADAPTATION.md)
- [Failure-class diagnosis playbook](docs/DEBUGGING_GUIDE.md)
- [Missing generators](docs/REPRODUCIBILITY_GAPS.md)
- [Device validation](docs/TEST_MATRIX.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)

Detailed handover documents are in English; the original Turkish versions
are kept alongside them with a `_TR` suffix. Shell commands, file manifests
and source paths are identical in both languages.

A clean full build is still incomplete. Some native/APK generation recipes are unavailable. Exact donor identities,
archive hashes and download entry points are recorded in docs/firmware-lock.json. The repository now includes
read-only preflight checks, an upstream smali downloader, the OTA and Samsung
image extractors, metadata-aware unpacking helpers, and a direct donor staging
tool. It does not silently download a different firmware to fill those gaps.

The module-free candidate recipes `tools/build_audio_rom_candidate.sh` and
`tools/build_live_candidate.sh` are recorded session examples (2026-12-15)
with pinned manifests and hashes. They document a verified build sequence
— input hash checks, SELinux label checks and erofs image generation with
verification — but they are not a generic one-command builder. A new
candidate needs its own build-inputs manifest.

Use Linux with working xattr support. The onyx power RRO builder accepts
ANDROID_HOME or ANDROID_SDK_ROOT on Linux and Windows. Its Linux tool lookup
has source-level validation but has not been run end-to-end in the current
environment.

All imager scripts in this repository are for offline file generation. Device
installation and boot-chain modification are outside this guide.
