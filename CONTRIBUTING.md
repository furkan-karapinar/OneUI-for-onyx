# Contributing

This project is a documented OEM porting research effort, not only a One UI
patch collection. The following contributions are all valuable:

- One UI on onyx fixes, patches and validations.
- OEM porting experiments on other devices and with other interfaces
  (ColorOS, OxygenOS, HyperOS, OriginOS, MagicOS, Flyme and others).
- HAL compatibility solutions and vendor-boundary translations.
- General-purpose patch, extraction and verification tooling.
- Debugging methods, failure-class playbooks and sanitized log examples.
- Failed-experiment reports (as valuable as successes — they stop others
  from repeating the same dead end).
- Reproducibility improvements: closing generators, scripting manual
  steps, tightening assertions.
- Documentation improvements, including translations.

## How to report

Use the issue templates under `.github/ISSUE_TEMPLATE/`:

| Template | Use for |
| --- | --- |
| bug_report | A defect in the published sources or docs |
| oem_porting_experiment | A porting experiment on any device/OEM combination |
| device_adaptation | A device-specific adaptation report |
| hal_compatibility | HAL/service boundary mismatches and solutions |
| reproducibility_gap | A missing generator or unreproducible step |
| documentation_improvement | Corrections and additions to the docs |

Report the exact base firmware, source revision, enabled modules and
reproduction steps. Provide sanitized error excerpts and input/output
hashes. State an evidence category for each claim where possible:
verified on physical device, verified from source code, verified from
build artifacts, documented historical result, partially verified,
experimental, theoretical, unknown, not tested.

Distinguish a fix from a mitigation and a passed test from an untested
assumption. Include rollback behavior and regressions in audio,
brightness, AOD, NFC and SIM handling when changing framework, policy or
initialization.

## What not to include

Do not attach firmware blobs, private logs, phone numbers, IMSI/IMEI,
credentials, ADB keys, signing keys or personal files. Do not distribute
proprietary donor binaries under this repository's license. Keep each
change scoped and preserve original third-party attribution. Include
source for generated helpers and avoid broad SELinux or signature
verification bypasses.
