---
name: OEM porting experiment
about: A porting experiment on any device or OEM interface combination
title: ''
labels: porting-experiment
assignees: ''
---

This template exists for experiments beyond One UI on onyx: other devices,
other OEM interfaces, other donor/target combinations. Share failures too —
they prevent repeated dead ends.

**Target device**
Model, codename, bootloader state, installed custom ROM (name, version).

**Donor firmware**
OEM, device, exact build (AP/CSC where applicable), how obtained, SHA-256.

**What was attempted**
Extraction, patching, boot stage reached, adaptations tried.

**Result**
Working / partially working / failed. At which boot stage did it stop
(bootloader, kernel, init, zygote, SystemServer, SystemUI, launcher)?

**Evidence**
Sanitized log excerpts, tombstone ids, hash manifests. Attach an evidence
category per claim: verified on physical device / verified from source
code / documented historical result / not tested.

**Reusable lessons**
What would you tell another developer attempting a similar port?
