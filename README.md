# OneUI-for-onyx

Experimental One UI 8 porting work for the **POCO F7 Global (onyx)**, using
**Infinity X 3.12 / Android 16** as its device and vendor foundation.

This repository shares source patches, diagnostic tools and reversible KernelSU
experiments so other ROM developers can reproduce findings and continue the work.
It does not contain Samsung firmware, Qualcomm binaries, ROM images, signing
keys, personal device logs or chat history.

**This is a development project. A daily-driver release has not been validated.**
Files named `trial` include experiments and cannot all be enabled together.

## Current device validation

| Area | Result |
| --- | --- |
| Media and system audio | Tested on the project device |
| Earpiece, speaker and Bluetooth call audio | User-confirmed two-way audio |
| Bluetooth playback, reconnect and volume | Tested, long-duration coverage incomplete |
| Wi-Fi and cellular internet | Tested after correcting restricted networking |
| SIM contacts | SIM 2 provider readiness correction tested |
| NFC | Service and earlier tag read tested |
| Wireless DeX phone touchpad | Cursor, tap and two-finger scroll user-confirmed |
| Manual brightness | Fixed through Xiaomi composer backlight property |
| AOD and wake after brightness fix | User-confirmed |
| Automatic brightness | Open issue, deferred |
| Battery accounting | Global 6500 mAh and 2+3+2+1 CPU profile selected |
| 90 W charging | Adapter profile detected, actual high-power charging unverified |
| Screen lock and fingerprint enrollment | Untested, avoid enrolling for this test setup |
| Camera capture and video | Full recording and lens coverage incomplete |
| IMS, VoLTE and Wi-Fi calling | Incomplete validation |
| QESD | Original implementation registered in a diagnostic process, integration incomplete |

The device test configuration intentionally disables file-based encryption and
ADB authentication. It is unsuitable for sensitive personal data or exposed
wireless debugging. These choices are not a recommended release configuration.

## Developer onboarding

Start with the [documentation index](docs/INDEX.md). The detailed Turkish guide covers host setup, donor downloads, input hashes, staging, patching, image metadata, known gaps and device validation.

Quick local checks

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python tools/preflight.py tools
```

The preflight command reports missing tools and does not contact a phone. Firmware download entry points are in [INPUTS_TR.md](docs/INPUTS_TR.md). Full rebuild limitations are explicitly listed in [REPRODUCIBILITY_GAPS_TR.md](docs/REPRODUCIBILITY_GAPS_TR.md).

## Source layout

- `xmos/patch_*.py` contains targeted framework and vendor compatibility patchers.
- `xmos/dextool.py` inspects and edits supported DEX containers.
- `tools/rom_bake.sh` applies staged inputs to an offline build tree.
- `tools/repack*.sh` and `tools/image_output.sh` manage local image builds.
- `tools/oneui_*/` contains individual source modules and experiments.
- `tools/qesd_bridge_trial/` contains the experimental QESD process host.

See [BUILD.md](BUILD.md), [KNOWN_ISSUES.md](KNOWN_ISSUES.md) and
[CONTRIBUTING.md](CONTRIBUTING.md) before using these tools.

## Redistribution

Obtain the matching Infinity X and Samsung donor firmware independently.
Proprietary inputs are not licensed by this repository. Do not upload your
firmware, account data, device identifiers or signing keys in an issue.

Project-specific source in this snapshot is available under the MIT license.
Any pre-existing third-party notices and licenses retain their original terms.

The project is independent of Samsung, Xiaomi, POCO, Qualcomm and Infinity X.
