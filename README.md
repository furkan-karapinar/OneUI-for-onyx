# OneUI-for-onyx

![Source checks](https://github.com/furkan-karapinar/OneUI-for-onyx/actions/workflows/source-checks.yml/badge.svg)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Status: development snapshot](https://img.shields.io/badge/Status-development%20snapshot-orange)](KNOWN_ISSUES.md)

Experimental One UI 8 porting work for the **POCO F7 Global (onyx)**, using
**Infinity X 3.12 / Android 16** as its device and vendor foundation. The
method: the Samsung One UI 8 userland is grafted onto the Infinity X device
and vendor tree — the kernel, vendor, boot chain, recovery and modem/RIL
stay stock Infinity X, while three user partitions carry the adapted
Samsung content. See [docs/OVERVIEW.md](docs/OVERVIEW.md) for a visual
overview of the project and [docs/HANDOVER.md](docs/HANDOVER.md) for the
operating method and architecture.

## Exact firmware used in development

| Role | Version and identity |
| --- | --- |
| Target | POCO F7 Global, onyx |
| Infinity X base | **3.12 / Android 16 / OFFICIAL GAPPS / 22 August 2026** |
| Infinity X archive | Project_Infinity-X-3.12-onyx-22.08.2026-GAPPS-OFFICIAL.zip |
| Samsung donor | **Galaxy S23 SM-S911B / One UI 8 / Android 16** |
| Samsung region | **EUX (European Union)** |
| Samsung AP/PDA | **S911BXXS9EZCI** |
| Samsung CSC | **S911BOXM9EZCI**, OXM package |
| Samsung archive | SAMFW.COM_SM-S911B_EUX_S911BXXS9EZCI_fac.zip |

The archives and their SHA-256 checksums are pinned in
[firmware-lock.json](docs/firmware-lock.json). Use these identities instead
of selecting a moving "latest" release.

Download entry points are the
[exact Infinity X archive](https://sourceforge.net/projects/infinity-x/files/onyx/16/gapps/Project_Infinity-X-3.12-onyx-22.08.2026-GAPPS-OFFICIAL.zip/download)
and the matching
[Samsung EUX firmware page](https://samfw.com/firmware/SM-S911B/EUX/S911BXXS9EZCI).
The Samsung link is a third-party distribution page, not a file hosted by
this repository. Verify local archives against the lock file.

## Continue with an AI assistant

Yes. Clone this repository and start with [AI_HANDOVER.md](docs/AI_HANDOVER.md)
and AGENTS.md. They identify the exact donors, current architecture, tested
fixes, required inputs and unfinished generators.
Focused development can resume immediately. A complete clean rebuild still
requires the explicitly documented missing recipes.

This repository shares source patches, diagnostic tools and reversible KernelSU
experiments so other ROM developers can reproduce findings and continue the work.
It does not contain Samsung firmware, Qualcomm binaries, ROM images, signing
keys, personal device logs or chat history.

**This is a development project. A daily-driver release has not been validated.**
Files named `trial` include experiments and cannot all be enabled together.

## What a clone gives you today

The repository shares the complete toolchain and the sources of many
individual fixes, but it cannot yet rebuild the complete last-known-good
image set: a naive bake from the two donor firmwares produces an
incomplete candidate that should not be booted. The ordered work needed
to reach a bootable candidate is in
[REBUILD_ROADMAP.md](docs/REBUILD_ROADMAP.md), and the missing generators
are listed in [REPRODUCIBILITY_GAPS.md](docs/REPRODUCIBILITY_GAPS.md).
Until those generators are closed, expect to continue the project by
reproducing pipeline stages and developing individual fixes — not by
flashing a finished ROM.

## Current device validation

| Area | Result |
| --- | --- |
| Media and system audio | Tested on the project device |
| Earpiece, speaker and Bluetooth call audio | User-confirmed two-way audio |
| Bluetooth playback, reconnect and volume | Tested, long-duration coverage incomplete |
| Wi-Fi and cellular internet | Tested after correcting restricted networking |
| SIM contacts | SIM 2 provider readiness correction tested |
| NFC | Service and earlier tag read tested; the NFC settings screen crashed Settings with a null NfcAdapter (reproducible) |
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

## Device evidence

Photos captured from the project device on 2026-12-15. The on-screen build
identity matches the pinned donor table above. The visible SE for Android
status is Permissive because of the test configuration; the patch sources in
this repository are written for enforcing systems.

![Software information on the project device](docs/img/software-information.jpg)
![Battery information on the project device](docs/img/battery-information.jpg)

Longer recordings — the AOD clock and wake demo and the One UI 8 Display
settings with the working manual brightness slider — are attached to the
[v0.1.0-snapshot release](https://github.com/furkan-karapinar/OneUI-for-onyx/releases/tag/v0.1.0-snapshot).

## Developer onboarding

Start with the [documentation index](docs/INDEX.md). The roadmap from the
two firmware archives to a bootable candidate is in
[REBUILD_ROADMAP.md](docs/REBUILD_ROADMAP.md); device installation and
rollback are recorded in [FLASHING.md](docs/FLASHING.md).

Quick local checks

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python tools/preflight.py tools
```

The preflight command reports missing tools and does not contact a phone. Firmware download entry points are in [INPUTS.md](docs/INPUTS.md). Full rebuild limitations are explicitly listed in [REPRODUCIBILITY_GAPS.md](docs/REPRODUCIBILITY_GAPS.md).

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
