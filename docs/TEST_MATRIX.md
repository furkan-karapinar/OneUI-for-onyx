# Device validation and issue reporting

Keep test results and test gaps separate. Previous results in this table
belong to the development phone. They must be re-applied on the new image
candidate.

## Status categories

When reporting a result, use exactly one of these categories; a result
without a category is not accepted:

- Verified on physical device
- Partially working
- Working with workaround
- Working but unsafe for release
- Not working
- Not tested
- Regression risk
- Not validated on a clean build

Where possible also record: the tested artifact version, the test date,
the method, expected and actual results, evidence (log or measurement) and
known side effects. The development profile (SELinux Permissive, FBE and
ADB authentication disabled) and the release profile are different;
successes from the development profile require re-validation in the
release profile.

| Area | Previous result | Acceptance criteria on the new candidate |
| --- | --- | --- |
| Boot | Normal boots with test modules passed | Back-to-back normal boots, stable system_server and core services |
| SELinux | Enforcing | Same state must be preserved, new rules must be justified |
| Speaker | Hiss resolved | Media, ringtone, notification, alarm and volume levels |
| Voice call | Two-way audio passed on three paths | Earpiece, speaker, Bluetooth and transitions |
| In-call screen | Passed after CAMERA permission | Screen must stay on during a real call, no FGS error |
| Bluetooth | Connection and audio tests passed | Connection on unboxing, reconnection with screen off, audio and controls |
| Internet | Wi-Fi and LTE verified | DNS/HTTPS through an app, access after sleep |
| SIM | Second slot and contact-count ready marker verified | Correct slot, contact count, capacity, state after boot |
| IMS | Not completed | Operator registration, real VoLTE and Wi-Fi calling if available |
| Camera | Preview verified | Front/rear photo, video, playback, flash and lens switching |
| Microphone | Sample data received | Recording quality and different app paths |
| NFC | Service and previous physical tag test passed; NFC settings screen closed with an NfcAdapter null error, reproducible | Toggle on/off, reboot, tag reading and settings screen opening without crashing |
| DeX | Motion/tap/scroll passed | Session start, virtual device, resolution and long session |
| Manual brightness | Physical test passed | Low/medium/high, after sleep and return from AOD |
| AOD | Clock and wake-up passed | Clock display, wake-up and brightness must be preserved |
| Auto brightness | Issue open, deferred | Calibration and preference model as separate work |
| Charging | PD_PPS and 90 W profile notification observed | Real current/voltage and temperature at low charge level |
| Battery protection | Not verified | The setting actually being applied to hardware |
| Long idle | Not completed | Hourly consumption with screen off, network and Bluetooth continuity |
| Lock and fingerprint | Deferred | Separate test after authentication/encryption design |
| Quick Share | Ownership repaired, new transfer missing | Real file transfer and repetition after reboot |
| MTP/OTG | Missing | Real data transfer with a host device and accessories |
| QESD | Enrolled in experiment | Production integration and all relevant functions |

## Issue report template

```text
Device model and region
Donor build identities
Source commit
Input/output hash manifests
Enabled modules
Reproduction steps
Expected behavior
Observed behavior
Test time and a relevant short log
Last working candidate
Rollback result
```

Do not put IMEI, IMSI, SIM contact names/numbers, account information,
Wi-Fi passwords, ADB keys or personal files in the report.

## Interpreting logs

The line count in the crash buffer is not the crash count.
A file-start header or an old test entry can also produce lines.
Evaluate it together with the process name, time, failure reason and
user impact.

Stopping a helper service is not the same result as tying its function
into Infinity X. Stopping must be recorded as a mitigation.
An unrelated error in the general crash buffer does not require
repeatedly suspending the working audio/brightness modules.
PID stability of the relevant services and functional tests must be
taken as the basis.

## Release gate

The image set must be complete, the summaries verified and tried on the
device. Which extra modules the installation needs must be stated
explicitly. Source checks being green does not show that the ROM boots
or is suitable for daily use.
