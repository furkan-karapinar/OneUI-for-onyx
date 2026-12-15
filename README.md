# OneUI-for-onyx

![Source checks](https://github.com/furkan-karapinar/OneUI-for-onyx/actions/workflows/source-checks.yml/badge.svg)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Status: development snapshot](https://img.shields.io/badge/Status-development%20snapshot-orange)](KNOWN_ISSUES.md)

## Project overview

**OneUI-for-onyx** runs Samsung's One UI 8 (Android 16) on the
**POCO F7 Global (onyx)** by grafting the Samsung userland onto the
**Infinity X 3.12** custom Android. The Infinity X kernel, vendor, boot
chain, recovery and modem/RIL stay untouched; the three user partitions
(`system`, `system_ext`, `product`) carry the adapted Samsung content.
The build runs on the device today, with call audio, media sound, SMS,
DeX touchpad, manual brightness, battery health and more verified by the
device owner — and a fully reproducible rebuild still has open work
([Reproducibility status](#reproducibility-status)).

Start with the visual overview: [docs/OVERVIEW.md](docs/OVERVIEW.md).

## Project vision

This project is not only a One UI port for one device. It is a
**proof of concept for a generalized OEM porting method**: showing that a
modern OEM interface can run on another vendor's hardware foundation,
documenting how it was achieved, and preserving what worked, what failed
and why — so that other developers can attempt ports of other OEM
interfaces (ColorOS, OxygenOS, HyperOS, OriginOS, MagicOS, Flyme and
others) on other devices with a lower starting cost.

The repository is deliberately open about its limits: verified results
are separated from theory, failed experiments are recorded, and the
method is **not** claimed to work everywhere. See
[docs/PORTING_METHODOLOGY.md](docs/PORTING_METHODOLOGY.md) for the
generalized method and
[docs/PORTING_OTHER_OEMS.md](docs/PORTING_OTHER_OEMS.md) for how it
could be applied to other OEM interfaces.

## Why this project exists

- Traditional custom ROM work stops at AOSP: device trees and kernel
  bring-up, then a near-stock system. Porting a *different OEM's userland*
  onto a working custom ROM is a different, under-documented discipline.
- This project documents that discipline on a real device with real
  evidence: which Samsung components were taken, what had to change, what
  stayed, which crashes appeared and how each was diagnosed.
- The goal is knowledge transfer: a developer who reads this repository
  should understand not only what was done, but why, what went wrong, and
  how to start a similar port of their own.

## Porting architecture

Samsung One UI 8 userland (framework, services, SystemUI, Settings,
Samsung audio clients) is adapted onto the Infinity X device and vendor
tree. Every hardware-facing layer (kernel, HALs, modem, boot chain) comes
from the target's working custom ROM; every interface-facing layer comes
from the Samsung donor, with a translation patch at each mismatch.
Details and diagrams: [docs/OVERVIEW.md](docs/OVERVIEW.md) and
[docs/HANDOVER.md](docs/HANDOVER.md).

## Current status

This is a **development snapshot, not a daily-driver release**. The
running configuration is validated on the project device; a clean
full rebuild has missing generators.

| Working (device-verified) | Not yet |
| --- | --- |
| Boot, system stability, SELinux Enforcing (dev profile) | Full clean rebuild (missing generators) |
| Two-way call audio (earpiece/speaker/BT) | VoLTE, Wi-Fi calling, IMS completion |
| Media, notification, ring and system sound | Automatic brightness (open) |
| SMS, mobile data, Wi-Fi | Camera photo/video capture coverage |
| Bluetooth media and reconnect | Fingerprint unlock in daily use |
| SIM contacts, battery health, 90 W profile | Lock credentials validation |
| Manual brightness, AOD, wake | eSIM (donor expects it, hardware lacks it) |
| Wireless DeX touchpad | MTP/OTG coverage |

Full tables: [docs/TEST_MATRIX.md](docs/TEST_MATRIX.md) and
[KNOWN_ISSUES.md](KNOWN_ISSUES.md).

## Required firmware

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
[docs/firmware-lock.json](docs/firmware-lock.json). Use these identities
instead of selecting a moving "latest" release. Download entry points are
the [exact Infinity X archive](https://sourceforge.net/projects/infinity-x/files/onyx/16/gapps/Project_Infinity-X-3.12-onyx-22.08.2026-GAPPS-OFFICIAL.zip/download)
and the matching [Samsung EUX firmware page](https://samfw.com/firmware/SM-S911B/EUX/S911BXXS9EZCI).
The Samsung link is a third-party distribution page, not a file hosted by
this repository. Verify local archives against the lock file.

## Getting started

```sh
git clone https://github.com/furkan-karapinar/OneUI-for-onyx.git
cd OneUI-for-onyx
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python tools/download_smali.py
python tools/preflight.py tools
```

`preflight` is read-only and does not contact a phone. Host setup, SDK/NDK
and smali details: [docs/GETTING_STARTED.md](docs/GETTING_STARTED.md).
Firmware inventory: [docs/INPUTS.md](docs/INPUTS.md). The ordered path
from the two firmware archives to a bootable candidate:
[docs/REBUILD_ROADMAP.md](docs/REBUILD_ROADMAP.md).

### Where should you start?

| You want to… | Start with |
| --- | --- |
| **A.** Develop this One UI on onyx port further | [docs/AI_HANDOVER.md](docs/AI_HANDOVER.md), then [docs/REBUILD_ROADMAP.md](docs/REBUILD_ROADMAP.md) and the punch lists |
| **B.** Port One UI (or another UI) to another device | [docs/PORTING_METHODOLOGY.md](docs/PORTING_METHODOLOGY.md), [docs/DONOR_SELECTION.md](docs/DONOR_SELECTION.md), [docs/FIRST_BOOT_GUIDE.md](docs/FIRST_BOOT_GUIDE.md) |
| **C.** Port a different OEM interface with this method | [docs/PORTING_OTHER_OEMS.md](docs/PORTING_OTHER_OEMS.md), [docs/HAL_ADAPTATION.md](docs/HAL_ADAPTATION.md), [docs/DEBUGGING_GUIDE.md](docs/DEBUGGING_GUIDE.md) |

## Developer documentation

All documents are indexed in [docs/INDEX.md](docs/INDEX.md), including
the architecture ([docs/HANDOVER.md](docs/HANDOVER.md)), the tool
reference ([docs/TOOLS_REFERENCE.md](docs/TOOLS_REFERENCE.md)), the
build pipeline ([docs/BUILD_PIPELINE.md](docs/BUILD_PIPELINE.md)), device
installation and rollback ([docs/FLASHING.md](docs/FLASHING.md)),
debugging ([docs/DEBUGGING_GUIDE.md](docs/DEBUGGING_GUIDE.md)), the
development history
([docs/DEVELOPMENT_HISTORY.md](docs/DEVELOPMENT_HISTORY.md)) and the
record of failed experiments
([docs/FAILED_EXPERIMENTS.md](docs/FAILED_EXPERIMENTS.md)). The
original Turkish versions of the core documents are kept alongside with
a `_TR` suffix.

## Generalized OEM porting

The methodology in [docs/PORTING_METHODOLOGY.md](docs/PORTING_METHODOLOGY.md)
is written to be OEM-agnostic, but only the One UI on onyx path is
verified. Other OEM interfaces bring different framework dependencies,
extraction routes and signature requirements; what transfers and what
does not is analyzed in
[docs/PORTING_OTHER_OEMS.md](docs/PORTING_OTHER_OEMS.md). Do not assume
any Samsung-specific patch applies elsewhere.

## Reproducibility status

A clean clone plus the two pinned firmware archives reproduces the
toolchain, extraction, staging and many individual artifacts today. The
complete last-known-good image set is not yet reproducible: some
historical generation chains remain missing and are tracked as explicit
punch lists in
[docs/REPRODUCIBILITY_GAPS.md](docs/REPRODUCIBILITY_GAPS.md) and
[docs/SERVICES_CHAIN_RECOVERY.md](docs/SERVICES_CHAIN_RECOVERY.md). The
order of work to close them is in
[docs/REBUILD_ROADMAP.md](docs/REBUILD_ROADMAP.md). A naive bake from
the two firmwares produces an incomplete candidate that must not be
booted.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Contributions beyond One UI on
onyx patches are explicitly welcome: other-device porting experiments,
HAL compatibility work, general tooling, extraction tooling, debugging
methods, failed-experiment reports and documentation. Structured issue
templates exist for
[bug reports](.github/ISSUE_TEMPLATE/bug_report.md),
[porting experiments](.github/ISSUE_TEMPLATE/oem_porting_experiment.md),
[HAL compatibility](.github/ISSUE_TEMPLATE/hal_compatibility.md),
[reproducibility gaps](.github/ISSUE_TEMPLATE/reproducibility_gap.md) and
[documentation](.github/ISSUE_TEMPLATE/documentation_improvement.md).

## Safety and security

Do not lock a bootloader, and never modify the boot chain as part of
these experiments. The development test configuration ran with SELinux
Permissive, file-based encryption and ADB authentication disabled — these
are deliberate development conveniences and are **not** a release
profile; a release candidate must re-enable them and revalidate.
[docs/FLASHING.md](docs/FLASHING.md) records device installation and
rollback with explicit confirmation gates. Never distribute proprietary
donor binaries under this repository's license, and never include
personal data, account information, device identifiers or signing keys
in issues.

## Credits and licensing

Project-specific source in this snapshot is available under the
[MIT license](LICENSE). Any pre-existing third-party notices and licenses
retain their original terms. The Samsung and Infinity X firmware inputs
are proprietary and are not distributed by this repository. The project
is independent of Samsung, Xiaomi, POCO, Qualcomm and Infinity X.
