# Failed experiments

Record of experiments that did not reach their goal. Each entry states
what was tried, what actually happened, and what the verified evidence
does and does not show. Nothing in this document is declared failed
without evidence; where the evidence is thin, the entry says so.

Evidence tags:

| Tag | Meaning |
| --- | --- |
| [verified] | Root cause (or failure itself) confirmed by an observation recorded in a project document. |
| [probable] | Cause fits all recorded evidence, but a direct confirming observation is missing. |
| [insufficient evidence] | The documents record the outcome but not enough to name a cause. |

Status values: **abandoned** (no current work), **superseded** (replaced
by another approach), **mitigated** (in use with a guard), **open**
(still active).

## 1. Infinity X Bluetooth APEX (ix_bt.capex) direct replacement

| Field | Record |
| --- | --- |
| Goal | Use the Infinity X Bluetooth APEX package as a donor input for the One UI guest Bluetooth stack. |
| Method | Carry the APEX (ix_bt.capex) in the stage inventory as a candidate input. |
| Expected result | A working Bluetooth path assembled from Infinity X donor parts, consistent with other successful donor inputs. |
| Actual result | The input was marked a failed experiment input in the reference stage manifest. |
| Symptoms | Not recorded in the available documents. |
| Logs | None recorded. |
| Root cause | [insufficient evidence] The INPUTS.md entry ("Failed experiment input, do not add to the daily profile") records the decision, not the failure details. |
| Why abandoned | The manifest instruction is explicit: it must not be added to the daily profile. |
| Next approach | None recorded. Bluetooth works in the port through the guest module path instead (verified speaker, A2DP and call audio in gunluk-kullanim-dogrulama.md). |
| Worth retrying? | Not without new evidence of what failed. Any retry needs its own failure record first. |

**Evidence:** [verified - abandonment] INPUTS.md stage table marks
ix_bt.capex as a failed experiment input excluded from the daily profile.
[insufficient evidence - cause] No failure narrative is recorded.

## 2. QESD servicemanager restart for late VINTF registration

| Field | Record |
| --- | --- |
| Goal | Make the Samsung guest satisfy the Qualcomm QESD vendor client's endless `IQesdSys/default` discovery loop by registering the missing Binder service from the Infinity X donor. |
| Method | Instantiate the original `QesdkSysServiceImpl(Context)` in a separate app_process with system UID; add the donor VINTF manifest (`vendor.qti.qesdsys.service.xml`) as a read-only post-fs-data overlay; restart servicemanager once so its cache refreshes. |
| Expected result | `IQesdSys/default` registers on a normal boot and vendor clients stop retrying. |
| Actual result | Interim steps partially worked, then the approach failed at the audio level. Sequence: (1) first manifest registration attempt hit a VINTF declaration error; (2) the overlay was visible to a fresh `vintf fm` read, but the running servicemanager kept rejecting registration as VINTF-missing, proving a cache built before the manifest existed; (3) a single servicemanager restart made `IQesdSys/default` register successfully (init re-runs the main/hal/early_hal service classes on such a restart); (4) after that restart, audioserver ran but `media.audio_flinger` and `media.audio_policy` never registered, system_server's AudioService blocked at start, the NFC application and default network never came up. The session was declared unfit for normal use and the module was disabled. |
| Symptoms | With the module enabled on a normal boot, init logged about 1,332 QESD retry lines in roughly seven minutes (about 5,300 init errors in an earlier 33-minute session, with roughly 1.2 s of client CPU time). No user-visible function loss or battery effect was measured in that session. |
| Logs | Sanitized summary: init retry lines for `IQesdSys/default` dominated the window; after the servicemanager restart, `service list` lacked `media.audio_flinger`/`media.audio_policy` while audioserver was running; run.log recorded `implementation constructed` and `service registered`. |
| Root cause | [verified] Two separate causes: (a) the late-injection design cannot work - servicemanager builds its cache before a post-fs-data overlay appears, so the manifest must be in the image before first read; (b) restarting servicemanager restarts the service classes that depend on it (audio), which blocks boot. |
| Why abandoned | The restart method breaks audio boot, so it is not a supported installation or testing procedure. The module was disabled and normal boot restored. |
| Next approach | Production requires the VINTF manifest present in the real system_ext image before servicemanager's first read, a production security design for the system-UID host (not the KernelSU domain), and full verification that vendor calls return correct results, with audio, NFC, network and boot all passing on the same candidate. |
| Worth retrying? | Only as the image-integrated design above. Restarting servicemanager must not be retried as an installation method. The retry loop itself (symptom) remains the standing production goal to end. |

**Evidence:** [verified] QESD.md steps 1-8; qesd-bridge-trial-2026-12-15.md
(service manager cache validation, restart fan-out, audio block);
KNOWN_ISSUES.md "Specific findings".

## 3. Restricted networking regression (restricted_networking_mode=1)

| Field | Record |
| --- | --- |
| Goal | (Diagnostic session) Restore working application network access on the 2026-12-15 build. |
| Method | Separate UID-level access from global settings: compare LTE registration, adb shell DNS access, and the app UID's own DNS/HTTPS results; inspect Android's global `restricted_networking_mode` setting. |
| Expected result | Identify which layer blocked apps and return that layer to normal. |
| Actual result | Apps carried `RESTRICTED_MODE` in their UID records while the shell could still resolve and reach the internet; the global setting was 1. Setting it to 0 restored application network access over mobile data and Wi-Fi, confirmed by an independent test app resolving DNS and receiving HTTP 200/204 responses, surviving reboot. |
| Symptoms | Apps without internet while shell-level network tests passed. |
| Logs | Not retained; the state was read via settings queries. |
| Root cause | [probable] The global `restricted_networking_mode=1` state caused the restriction. What had enabled the setting earlier was not determined. |
| Why closed (not abandoned) | The setting was reverted and verified by a rebooted re-test; the test app was removed afterwards. |
| Next approach | If it recurs, find the writer of the setting before changing it again; the earlier origin remains unknown. |
| Worth retrying? | No action needed while the setting stays 0; the diagnostic lesson (shell access never proves app UID access) is already adopted. |

**Evidence:** [verified - behavior and fix] rom-gerileme-2026-12-15.md.
[probable - origin] the enabling actor was not determined.

## 4. Samsung USB helper exits under the guest

| Field | Record |
| --- | --- |
| Goal | Keep Samsung's USB-related helpers running in the guest, as Samsung's configuration expects. |
| Method | Observe helper behavior on normal guest boots; keep helpers enabled and monitor their exit/restart behavior. |
| Expected result | Helpers reach a steady state on their own. |
| Actual result | The Samsung USB helper repeatedly exits when Samsung-specific device nodes are unavailable. A repeated FORTIFY fault line (`pthread_mutex_lock ... destroyed mutex`) from `ss_conn_daemon2_service` was observed on a boot where the QESD bridge was disabled, proving the fault belongs to the old Samsung USB helper, not to any trial module. |
| Symptoms | Helper exits and restarts; unrelated fault lines in the boot log. |
| Logs | Sanitized: the single FORTIFY mutex line per affected boot, attributed by process name. |
| Root cause | [probable] Samsung-specific device nodes and services absent on the onyx hardware/host combination. |
| Why not abandoned | The affected features are not proven lost; the helper failure itself has no verified user-facing consequence yet. |
| Next approach / current mitigation | A retry guard keeps the helper exits from suspending verified fixes (the health scripts no longer require an empty crash buffer, and unrelated entries are recorded separately). KNOWN_ISSUES.md states this is a mitigation, not an implementation of the helper features. |
| Worth retrying? | Implementing the actual helper features: only after the Samsung-specific dependencies are inventoried. This remains a known gap. |

**Evidence:** [verified - exits and attribution]
qesd-bridge-trial-2026-12-15.md (boot log observation), KNOWN_ISSUES.md
deferred work. [probable - cause] device-node absence, not directly
observed.

## 5. NFC settings screen crash (NfcAdapter null)

| Field | Record |
| --- | --- |
| Goal | NFC functioning as a daily-driver feature, including its settings surface. |
| Method | Open the NFC settings screen on the 2026-12-15 build with the vendor NXP service up; repeat to confirm reproducibility. |
| Expected result | The settings screen opens and reflects NFC state. |
| Actual result | Settings crashed with a null `NfcAdapter` every time the screen was opened, reproducibly, while the NXP hardware service was registered. In an earlier configuration the same setup had read physical tags, so the vendor path has worked at least once; the Android NFC service path is the missing piece. |
| Symptoms | Reproducible Settings crash on screen open. |
| Logs | Crash recorded as a Java null-dereference in Settings; about 250,000 daily log lines before the screen was opened contained no Java or native crash, ANR or watchdog kill, isolating the trigger to the screen itself. |
| Root cause | [probable] The Android NFC service expected by `NfcAdapter` is absent in this configuration, so the adapter reference is null. The exact reason the service did not start is not yet determined. |
| Why not abandoned | Open item; a dedicated integration attempt of the Android NFC service path is planned before any daily-driver candidate. |
| Next approach | Dedicated NFC service integration attempt; the earlier tag-reading configuration shows the vendor side works, so the focus is the framework service registration path. |
| Worth retrying? | Yes - this is the active plan, not a dead end. |

**Evidence:** [verified - crash and reproducibility] KNOWN_ISSUES.md,
gunluk-kullanim-dogrulama.md. [probable - cause] service-path absence.

## 6. Rebuilding donor images on Windows paths without xattr support

| Field | Record |
| --- | --- |
| Goal | Produce image trees with full metadata (ownership, modes, SELinux labels, file capabilities) on the Windows working environment. |
| Method | Attempt extraction/rebuild with the locally available EROFS tools, including `fsck.erofs --xattrs` and an Android `mkfs.erofs` trial. |
| Expected result | Metadata-preserving extraction and rebuild without a Linux environment. |
| Actual result | `fsck.erofs --xattrs` returned `EOPNOTSUPP` even though the option is listed in the tool's help; an Android `mkfs.erofs` trial exited with `std::bad_cast` (observed with the One UI system C++ library; the tool ran with the vendor C++ library in a development trial, which is not a build recipe). Separately, a session found the WSL distribution invisible to the current Windows user, so the Linux toolchain was unavailable that day. |
| Symptoms | Tool errors above; no usable extracted tree. |
| Logs | Tool error output recorded in TROUBLESHOOTING.md. |
| Root cause | [verified] The available Windows-side binaries do not support the metadata path this project requires; the project rule is that a failed extracted tree is never a valid source. |
| Why abandoned | Unsupported path. Images must preserve xattrs/labels/capabilities, and a filesystem check alone cannot establish bootability (KNOWN_ISSUES.md). |
| Next approach | Linux build environment with metadata preservation verified: the `attr` package installed, and after extraction, comparison of at least one file's SELinux label and one capability-carrying file's value. When WSL is invisible, install or select it in the current user session; never touch another user's `ext4.vhdx`. |
| Worth retrying? | Retrying the Windows-native path: no. Retrying on a verified Linux toolchain: yes, that is the standing requirement. |

**Evidence:** [verified] TROUBLESHOOTING.md (xattr, bad_cast, WSL entries);
KNOWN_ISSUES.md blocker 4.

## 7. Old xmos_settings_trial battery rules missing from the new image policy

| Field | Record |
| --- | --- |
| Goal | Keep the Settings battery readings (health, capacity, cycle count) working on the new image, which already ships the patched SecSettings APK. |
| Method | Diagnose why the old xmos_settings_trial module's behavior did not carry over; compare the module's SELinux rules against the new image's policy recipe. |
| Expected result | The patched APK works once present in the image; the module's rules can be retired. |
| Actual result | The APK was in the image, but battery readings depended on rules the module had provided live: a `system_app` read permission on `vendor_sysfs_xm_power`. The new image's SELinux recipe lacked that rule, so the readings failed without the module. |
| Symptoms | Battery information unreadable on the new image until the rule was present. |
| Logs | SELinux denial evidence implied by the missing rule; no retained AVC record is cited. |
| Root cause | [verified] The image recipe did not include the module's policy rule; the module state and the image state were not reconciled when the new image was built. |
| Why closed | Fixed by carrying the rule into the image pipeline: the read rules were applied live via the oneui_settings_battery module and added to the rom_bake.sh policy. Enforcing stayed on; the screen showed health 94 percent, 6500 mAh, 346 cycles. |
| Next approach | Verified through image integration in rom_bake.sh so the dependency no longer lives only in a module. Automatic loading of the permission module after a reboot was not tried in that session and remains an open verification. |
| Worth retrying? | Not applicable - resolved. The general lesson stands: when a module provides policy rules, the image recipe must absorb them before the module is retired. |

**Evidence:** [verified - diagnosis and fix] rom-gerileme-2026-12-15.md
("Status of the Settings fixes").

## 8. First dex-trial artifact stopped Zygote at boot (alignment)

| Field | Record |
| --- | --- |
| Goal | Deliver a framework DeX status trial as a DEX patch built by tools/build_dex_trial.py on top of the installed framework.jar. |
| Method | Build the trial DEX, deploy through the development module, boot. |
| Expected result | Normal boot with the trial class available to SystemUI. |
| Actual result | The first attempt's DEX/ZIP alignment error stopped Zygote from starting Android. The module was disabled, boot was re-verified with the original file, and ART dexdump rejected the failed copy while accepting the corrected one. The second attempt booted and passed repeated manual broadcast tests with a stable SystemUI PID. |
| Symptoms | No Android boot; zygote-level failure before any system service. |
| Logs | Boot outcome recorded; ART dexdump verdicts recorded in rom-crash-test.md. |
| Root cause | [verified] Alignment error in the produced artifact; DEX validation and ZIP alignment are different checks and the first attempt validated only one. |
| Why closed | Fixed in the second attempt and validated on-device; the tested copy was hash-verified and archived with the test log. |
| Next approach | Completed for the trial. For integration, reuse the tested copy as the reference; every new copy needs fresh on-device ART validation. |
| Worth retrying? | N/A - superseded by the successful corrected attempt. |

**Evidence:** [verified] rom-crash-test.md ("Trial and rollback", "Trial
reproduction").

## Summary and gaps

| # | Experiment | Status | Cause confidence |
| --- | --- | --- | --- |
| 1 | ix_bt.capex direct replacement | abandoned | insufficient evidence |
| 2 | QESD servicemanager restart | abandoned | verified |
| 3 | restricted_networking_mode=1 | closed (reverted) | probable |
| 4 | Samsung USB helper exits | mitigated | probable |
| 5 | NFC settings NfcAdapter null crash | open | probable |
| 6 | Windows xattr-less image rebuild | abandoned (path) | verified |
| 7 | xmos_settings_trial policy rule gap | resolved | verified |
| 8 | dex-trial alignment failure | resolved | verified |

Known documentation gaps:

- Entry 1 lacks any failure narrative; its cause is marked insufficient
  evidence and must stay that way until a record appears.
- Entries 3, 4 and 5 record the outcome and behavior, but the enabling
  actor (entry 3), the exact device-node dependency (entry 4) and the
  reason the Android NFC service did not start (entry 5) are probable,
  not verified.
- No entry here covers the daily-driver readiness gaps (lock credential
  validation, camera capture, idle battery); those are KNOWN_ISSUES.md
  blockers, not failed experiments.
