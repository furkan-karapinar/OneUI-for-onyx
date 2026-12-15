---
name: Device adaptation report
about: A device-specific adaptation (brightness, battery, input, charging, sensors)
title: ''
labels: device
assignees: ''
---

Report a device-boundary adaptation: something the donor UI expects that
the target device provides differently.

**Area**
Audio / telephony / RIL / Bluetooth / NFC / display / touch / sensors /
fingerprint / vibration / battery / charging / thermal / power / GPU /
HWC / GNSS / other.

**Problem and symptom**
What failed or misbehaved, and how it was observed.

**Target device facts**
Device, custom ROM version, relevant system properties, nodes or HALs.

**Solution**
What property, mapping, permission or service change made it work.
Include the script or file if it is in this repository, or describe the
method if it is device-specific.

**Verification**
How it was tested and by whom (self-verified / owner-confirmed /
not tested). Note side effects and rollback behavior.
