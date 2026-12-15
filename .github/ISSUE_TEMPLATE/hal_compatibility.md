---
name: HAL compatibility issue
about: A HAL/service boundary mismatch between an OEM userland and a target vendor
title: ''
labels: hal
assignees: ''
---

Use this template for service-discovery, interface-descriptor, VINTF,
linker-namespace or permission-boundary mismatches observed while porting
an OEM userland.

**Boundary involved**
Which service/interface (e.g. `android.media.IAudioPolicyService`,
an OEM extension interface, a VINTF manifest entry)?

**Symptom**
User-visible behavior and the technical error (sanitized).

**Donor expectation vs target reality**
What the OEM userland expects; what the target vendor provides.

**Diagnosis path**
Tools used (dumpsys, lshal, logcat, readelf, policy analysis) and what
each showed.

**Proposed or tested solution**
What was changed, in which files/scripts, and its verification status
(verified on physical device / source-level only / theoretical).

**Side effects and risks**
Anything else the change could affect.
