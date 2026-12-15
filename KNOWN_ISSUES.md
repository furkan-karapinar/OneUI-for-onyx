# Known issues and validation gaps

## Release blockers

1. The complete image set with the latest native patches has not been boot-tested.
2. Lock credentials and fingerprint enrollment have not been validated against the
   modified encryption and authentication setup.
3. Camera photo/video capture, lens switching, IMS and long idle battery drain need
   dedicated coverage.
4. Generated image metadata must retain ownership, modes, SELinux labels and file
   capabilities. A successful filesystem check alone cannot establish bootability.

## Deferred work

- Automatic brightness needs calibration and validation of Samsung hysteresis and
  learned user preferences against onyx sensors.
- Battery protection controls and actual low-battery 90 W charging are unverified.
- QESD needs its framework VINTF declaration available before servicemanager first
  reads the manifest. Post-fs-data injection arrives too late.
- The QESD experiment runs original donor code in a separate system-UID process.
  It lacks a production SELinux design and complete permission-definition handling.
  It must not be enabled as a release component.
- Samsung USB helpers can repeatedly exit when Samsung-specific device nodes are
  unavailable. The retry guard is a mitigation, not an implementation of those
  features.
- Samsung battery helpers still reference Samsung-specific EFS paths.
- The donor advertises eSIM although POCO F7 hardware does not support it.
- Quick Share needs a fresh end-to-end transfer regression test.

## Specific findings

Manual brightness was fixed on the test device using
`ro.vendor.display.hwc_set_backlight=1` before the Xiaomi composer starts.
Changing this property after the composer has initialized does not reproduce
that test. AOD and wake were then checked by the device owner.

The light-event clock patch addresses an elapsed-time/uptime discrepancy. It
does not fix panel brightness or calibrate automatic brightness.

The in-call application required its declared CAMERA runtime permission to
start a camera foreground service. A real call passed after granting it.
Future builds need a reviewed default-permissions entry.

QESD registration succeeded after restarting servicemanager with the added
manifest visible. That restart left audio startup blocked, so it is not a
supported installation or testing procedure. Normal boot restored the phone.
While the trial module ran on a normal boot, init logged about 1332 QESD
retry lines in roughly seven minutes. No user-visible function loss or
battery effect was measured in that session; ending the service-search loop
remains the production goal.

Opening the NFC settings screen crashed Settings with a null NfcAdapter.
The crash was reproducible in the 2026-12-15 session while the vendor NXP
service was up and an earlier configuration had read physical tags. The
Android NFC service path needs a dedicated integration attempt before a
daily-driver candidate.
