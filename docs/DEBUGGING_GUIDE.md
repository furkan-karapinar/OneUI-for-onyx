# Debugging guide

This guide teaches how to diagnose failures in the One UI 8 port for POCO F7
onyx, not just which command to run. It is written from the recorded
experiences of this project. Log examples are sanitized: no identifiers,
no phone numbers, no account data.

Status tags used in the tool table:

| Tag | Meaning |
| --- | --- |
| [USED] | This project demonstrably used the tool; evidence is cited. |
| [AVAILABLE] | Standard Android tool present in the workflow, but no recorded use is cited here. |
| [PROJECT] | A tool this repository ships or builds itself. |

Related documents: [TROUBLESHOOTING.md](TROUBLESHOOTING.md) lists concrete
known situations, [QESD.md](QESD.md) records an experiment whose diagnosis
method is reused below, and [FLASHING.md](FLASHING.md) defines the safe
device access procedure. This guide explains the reasoning between those
steps.

## 1. Tool inventory

Know what each tool can and cannot see before using it. A tool that answers
one layer never proves another layer.

### Device side

| Tool | Purpose | Status and evidence |
| --- | --- | --- |
| adb | Shell access to the running guest, log capture, file pulls, reboot into other modes. Works only while Android (or fastbootd) is up; the first seconds after a format may lack authorization. | [USED] FLASHING.md captures logs with `adb logcat -b all -v threadtime` and reads boot properties. |
| fastboot | Bootloader mode: read-only checks (`getvar product`, `unlocked`, `current-slot`, `snapshot-update-status`) and flashing physical partitions. | [USED] FLASHING.md section 2.1. |
| fastbootd | Userspace fastboot; required for logical (dynamic) partitions. Verify `is-userspace: yes` and `is-logical:*: yes` before writing. | [USED] FLASHING.md section 2.3. |
| logcat | Main runtime log. Buffer choice matters: `main` for app logs, `system` for framework, `events` for am_cr/am_anr, `crash` for fatal exceptions, `all` when unsure. `threadtime` adds PID/TID and timestamps needed to group duplicates. | [USED] FLASHING.md; hata-triyaj.md counted events in the crash, events and DropBox sources separately. |
| dmesg | Kernel ring buffer; sees driver, low-memory-killer and mount errors that never reach logcat. Needs root on recent kernels. | [AVAILABLE] |
| pstore / ramoops | Kernel console surviving a reboot. The only source for early init, AVB and kernel panics after the device has reset. Bootloader fastboot has no portable pstore query; read it from a recovery shell. | [USED] FLASHING.md pulls `console-ramoops-0` from `/sys/fs/pstore`. |
| Tombstones | Native crash stack traces under `/data/tombstones/`. Needed for SIGSEGV/SIGABRT analysis once the process is gone. | [USED] rom-crash-test.md counted 53 text tombstone records. |
| DropBox | `/data/system/dropbox/` retains historical crash and ANR entries beyond the live log window. Count it separately from logcat; the same event appears in several sources and must not be summed. | [USED] rom-crash-test.md section "Past records". |
| dumpsys | Service-local state dumps (`dumpsys activity`, `dumpsys battery`, `dumpsys audio`). Also the mechanism behind the lmkd dump incident below. | [AVAILABLE] |
| `service list` | Enumerates registered Binder services. Confirms whether a service actually registered, independent of init or logs claiming it. | [USED] qesd-ve-ses-kanali.md verified `media.audio_flinger` and `media.audio_policy` after a boot. |
| lshal | Enumerates HIDL/AIDL HAL registrations. A guest-level alternative is grepping `service list` for `*/*` interface names. | [AVAILABLE] |
| getprop | Property state. Distinguishes "the flag never changed" from "the code changed the flag after something already read it". | [USED] FLASHING.md, qesd-bridge-trial checks (`sys.boot_completed`, `getenforce`). |
| `snapshotctl dump` | Virtual A/B snapshot state. Must read `none` before flashing; `merging` blocks a clean write. | [USED] FLASHING.md prerequisites. |
| avbtool | Inspects vbmeta flags and chain descriptors before any vbmeta decision. | [USED] FLASHING.md section 2.6. |

### Computer side

| Tool | Purpose | Status and evidence |
| --- | --- | --- |
| readelf / nm / llvm-objdump | ELF analysis: exported symbols (`nm -D --defined-only`), which functions reference a symbol, disassembly for symbol renaming decisions. | [USED] tools/patch_vibratorservice.py uses `nm` and `llvm-objdump`; xmos/remap_aidl.py builds on `llvm-objdump -d -C` output; patch_audioflags.py and patch_format24.py use `nm`. |
| baksmali / smali 2.5.2 | Disassemble and reassemble DEX. Version discipline matters: the 3.x family uses a different namespace and is not a drop-in. services.jar holds a `041` dex container; each sub-dex is carved out first. | [USED] xmos/patch_services.py, xmos/patch_knox.py. |
| jadx | Java-level decompilation for reading control flow quickly; never for producing code. | [AVAILABLE] |
| apkanalyzer | Package content, DEX method counts, APK comparison. | [AVAILABLE] |
| aapt2 + apksigner | Build and sign resource overlays and small APKs. | [USED] tools/oneui_onyx_power/build.py (aapt2 compile/link, apksigner sign/verify). |
| EROFS tools (mkfs.erofs, fsck.erofs) | Pack and verify image trees. Must preserve xattrs, SELinux labels and file capabilities; verified only in a Linux environment. | [USED] Linux build path; Windows limitations recorded in TROUBLESHOOTING.md. |
| secilc / policy CIL review | Compile and inspect SELinux policy. Used to check whether a rule exists before blaming SELinux for a denial. | [USED] secilc_infinityx is a stage input; oneui_settings_battery policy rules were added to rom_bake.sh. |
| crash_summary.py | [PROJECT] Counts threadtime-format records per event. It treats crash buffer, events, DropBox and tombstone as separate sources and never sums them. | [USED] rom-crash-test.md. |
| preflight.py | [PROJECT] Read-only input verification (archive hashes, extracted image hashes, stage manifest) before any build step. | [USED] INPUTS.md. |

Rule demonstrated by the restricted-networking incident: a shell-level
network test proves the shell UID's access, not an application UID's.
Separate layers are verified with separate measurements.

## 2. Failure-class diagnosis playbook

For every failure class, answer in order: which boot stage, which log
source, what distinguishes it from its nearest neighbor, how to trace from
symptom to root cause, and how to verify a fix. A fix is verified only by
a repeated observation under the same conditions that produced the failure,
with a clean control (the unmodified input) booting fine.

Summary table:

| Class | Stage | First log source | Distinguishing check |
| --- | --- | --- | --- |
| Bootloop | any | pstore console-ramoops, then logcat | Same first fatal line each cycle |
| SystemServer crash | framework start onward | logcat crash buffer | `Process: system`, fatal AndroidRuntime |
| Zygote crash | before system_server | logcat + pstore | Failure precedes any app start |
| Native crash | any | tombstones, logcat libc | `Fatal signal` in signal number |
| Missing shared library | app/service start | logcat dlopen/dex2oat | `library ... not found` |
| Missing symbol | native load or JNI call | logcat, tombstone | `cannot locate symbol` |
| ClassNotFoundError family | class load | logcat AndroidRuntime | Exact exception subtype |
| SecurityException | any Binder call | logcat + audit | Exception plus AVC line pair |
| HAL service not found | framework/vendor | init + libbinder waits | `waitForService` blocking |
| Binder transaction failure | any IPC | logcat, crash buffer | `ParcelFormatException`, bad type |
| VINTF incompatibility | servicemanager/hwserv | init, servicemanager log | Registration rejected, manifest missing |
| SELinux AVC denial | any | kernel audit via logcat | `avc: denied` with scontext/tcontext |
| Resource mismatch | resource resolution | logcat Resource/ResTable | Wrong id, failed lookup, overlay absent |
| APK signature mismatch | package install/scan | PackageManager log | `INSTALL_PARSE_FAILED`/signature lines |
| Privileged permission denial | package grant | privapp-permissions log | `Privileged permission` denial list |
| init service failure | init execution | init log lines | `onrestart`, exit code, rc file |
| Dynamic partition size | fastbootd write | fastboot output | `Resizing`/`Writing` FAILED stage |

### Bootloop

- **Stage:** anywhere from kernel to launcher.
- **Sources:** pstore `console-ramoops` first, then a full logcat from as
  early as ADB authorizes.
- **Distinguish:** count cycles until one complete fatal line repeats
  identically. Different errors each cycle mean a chain of failures; fix
  nothing based on the first cycle alone. If the device resets before ADB,
  ramoops is the only early evidence.
- **Trace:** find the last successful stage marker (`zygote` started,
  `system_server` started, `boot_completed`) in the repeating window; the
  failure is at the next missing marker.
- **Verify:** the device reaches the previously missing marker on a clean
  boot, and the unmodified control input still boots.
- **Project evidence:** a first dex-trial alignment error stopped Zygote
  before anything else started; the module was disabled and a boot with the
  original file verified before any second attempt (rom-crash-test.md).

### SystemServer crash

- **Stage:** framework services initialization and steady state.
- **Sources:** logcat crash buffer (fatal AndroidRuntime with
  `Process: system`), `events` for am_cr, DropBox for history.
- **Distinguish:** a crash during phase 480/600 boot phases names the
  service; a crash at runtime names the call site. A watchdog kill shows
  no Java exception - it appears as `Watchdog` death or `!*!* process
  system_server has died`, and the missing piece is what held the lock.
- **Trace:** from the exception frame, find the owning method in the
  decompiled services.jar; ask what remote side provides that method's
  dependencies (a Samsung-only HAL, a Samsung-only transaction) and
  whether the guest has one.
- **Verify:** the same boot phase passes with a stable system_server PID
  across a normal reboot; crash buffer stays empty for the boot.
- **Project evidence:** three such cases are reconstructed step by step in
  section 3.

### Zygote crash

- **Stage:** before any system service starts; the device resets or
  restarts zygote continuously.
- **Sources:** pstore, early logcat, dex2oat and ART verification lines.
- **Distinguish:** ART rejects the artifact (verification failure,
  alignment error) versus a native abort inside zygote. ART messages name
  the DEX file; native aborts produce a tombstone.
- **Trace:** which artifact changed last. In this project the answer is
  always a patcher output; the step is to run ART's dexdump on the exact
  device copy and compare against the accepted original.
- **Verify:** the corrected artifact passes dexdump and one full boot
  where zygote stays up; then remove the trial module and re-verify the
  original boots.
- **Project evidence:** the first dex trial failed on a ZIP alignment
  error; ART dexdump rejected the failed copy and accepted the corrected
  one (rom-crash-test.md).

### Native crash (SIGSEGV / SIGABRT / SIGSYS)

- **Stage:** any process.
- **Sources:** tombstones for the full backtrace; logcat libc lines for
  the moment; DropBox `system_app_native_crash` records for history.
- **Distinguish:** signal number and abort reason. SIGABRT from an assert
  or FORTIFY check (for example a destroyed mutex report) is a
  programming-contract failure; SIGSEGV is a pointer failure; SIGSYS is
  seccomp or SELinux killing a syscall.
- **Trace:** map the top frame to a symbol with `nm`/`llvm-objdump` if the
  binary is a project patch target. Zygote-context aborts in Samsung apps
  (recorded in rom-crash-test.md) indicate the app expects Samsung's
  zygote configuration; verify the context before touching the binary.
- **Verify:** the crashing call path runs again without a tombstone, and
  unrelated tombstone counts do not grow.
- **Project evidence:** tombstone groups in rom-crash-test.md included
  36 fabric_crypto, 9 zygote64 and 8 helper-process SIGSYS records.

### Missing shared library

- **Stage:** classloader open of an APK/JAR, or native dlopen.
- **Sources:** logcat lines `library ... not found`, `dlopen failed`;
  PackageManager warnings during scan.
- **Distinguish:** the missing file itself (path spelled wrong, not
  packed into the image) versus a file present but unreadable (mode,
  SELinux label) versus present but wrong ABI.
- **Trace:** check the file exists in the image tree with correct
  labels/permissions, then check the classloader/`package` declaration
  path. EROFS trees built without xattr support produce exactly the
  second case; see TROUBLESHOOTING.md.
- **Verify:** the class loads and the dependent feature works end to end,
  not merely that the file is present.

### Missing symbol

- **Stage:** dlopen of a patched native library, or first JNI call.
- **Sources:** `dlopen failed: cannot locate symbol` in logcat; build-time
  `nm` output.
- **Distinguish:** symbol absent in the base library (wrong donor,
  wrong build) versus present but renamed (for example a Samsung-only
  `Seh`-prefixed symbol) versus unresolved because of a namespace/DT_NEEDED
  difference.
- **Trace:** `nm -D --defined-only` on the base library; if the symbol is
  not there, disassemble the caller (`llvm-objdump -d -C`) and find what
  the guest actually provides. This is the standard first step before any
  binary patch in this project (patch_vibratorservice.py,
  patch_audioflags.py).
- **Verify:** the library loads, the JNI call path is exercised by the
  real feature, and the ELF layout check passes.
- **Project evidence:** libvibratorservice_xmos.so's production notes
  require an ELF layout verification after patching (INPUTS.md).

### ClassNotFoundException / NoSuchMethodError / VerifyError

- **Stage:** class load or class link.
- **Sources:** logcat AndroidRuntime or `ClassNotFound` wrappers; ART
  verification messages for VerifyError.
- **Distinguish:** ClassNotFoundException means the class is not on the
  path at all; NoSuchMethodError means the class loaded but the call
  target does not exist in this build (a version mismatch);
  VerifyError means the DEX itself fails verification (bad patching,
  hidden-API flag problems).
- **Trace:** for NoSuchMethodError, compare the method against the exact
  base JAR hash the patcher documented; for VerifyError, baksmali/re-smali
  round trip and hidden-API flag state. baksmali 2.5.2 does not understand
  Android 16 hidden-API restriction levels 6/7; patch_knox.py rewrites
  them to level 5 with a documented one-byte transformation.
- **Verify:** the calling feature runs its full flow; hidden-API flags
  are preserved per the original member order (rom-crash-test.md).
- **Project evidence:** a QESD bridge process hit
  ClassNotFoundException plus a native abort because it could not read its
  own working directory with the system UID; moving the files to a
  root:system 750 path fixed the load (qesd-bridge-trial-2026-12-15.md).

### SecurityException

- **Stage:** any privileged call.
- **Sources:** logcat exception plus the paired kernel audit line.
- **Distinguish:** a framework-level check (missing permission grant,
  wrong UID) versus an SELinux denial. The Java exception names the
  check; the audit line names the SELinux decision. One without the other
  is a different class.
- **Trace:** read which permission the exception names, then check the
  grant path (privapp-permissions XML, default-permissions) before
  writing any policy rule.
- **Verify:** the exact call succeeds and Enforcing remains on.
- **Project evidence:** an audit line alone did not prove a blocked
  action in hata-triyaj.md; the recorded `permissive=1` samples show why
  audit lines must be paired with the actual failed call before acting.

### HAL service not found

- **Stage:** framework service start or feature use.
- **Sources:** init retry lines, libbinder/libhidl wait messages, `service
  list`.
- **Distinguish:** the HAL process never starts (init rc absent or
  failing), it starts but never registers, or it registers a different
  interface name than the client expects. These are three different
  causes behind one symptom.
- **Trace:** match the exact interface string the client waits on with
  `service list` output. Samsung clients frequently ask for `Seh`
  extension interfaces that never exist on the guest vendor; the standard
  project answer is a bounded fallback in the client (patch 3 and patch 20
  of patch_services.py), never weakening servicemanager.
- **Verify:** the retry loop stops; the count of init/libc wait lines
  drops to zero over a representative window.
- **Project evidence:** the QESD vendor client produced roughly 5,300
  init errors in 33 minutes; ending the loop, not satisfying it, is the
  accepted production goal (qesd-ve-ses-kanali.md, QESD.md).

### Binder transaction failure

- **Stage:** any IPC; frequently visible only on the callee's process.
- **Sources:** crash buffer (`ParcelFormatException`,
  `DeadObjectException`), tombstones if native.
- **Distinguish:** transaction code not recognized by the remote side
  (Samsung-only transaction codes reaching a host service) versus marshals
  of mismatched types versus a dead peer.
- **Trace:** identify both sides of the transaction. If the transaction is
  Samsung-only and the remote is the host's implementation, the fix is
  containment at the caller, not a protocol change.
- **Verify:** the calling service survives its boot phase; the
  transaction never reappears in the crash buffer.
- **Project evidence:** the CameraServiceWorker case in section 3.1.

### VINTF incompatibility

- **Stage:** servicemanager/hwservicemanager registration and lookup.
- **Sources:** servicemanager messages in init output, `vintf fm` reads.
- **Distinguish:** manifest declaration missing (registration and lookup
  both fail), manifest present but cached too late (fresh reads see it,
  the running manager rejects), or declaration present but the interface
  never registered.
- **Trace:** run a fresh `vintf fm`/manifest read after the change. If a
  fresh read sees the declaration and the running manager still rejects,
  the cache predates the change: late injection is the root cause, and no
  amount of retrying the registration fixes it.
- **Verify:** the interface registers on a normal boot with the manifest
  in the image before first read, and restart of the manager is not part
  of the verified procedure.
- **Project evidence:** QESD.md records exactly this sequence and why a
  servicemanager restart was abandoned (section 3.3 and
  [FAILED_EXPERIMENTS.md](FAILED_EXPERIMENTS.md) entry 2).

### SELinux AVC denial

- **Stage:** any operation in Enforcing mode.
- **Sources:** kernel audit lines surfaced through logcat; rate-limited
  audits lose entries.
- **Distinguish:** first check the policy actually contains (or lacks)
  the rule; second check whether the denial is the real cause (the action
  might have failed earlier for another reason). An audit line with
  `permissive=1` records a would-be denial under permissive behavior.
- **Trace:** scontext, tcontext, tclass and the requested permission;
  write the narrowest rule that grants exactly that. Project policy
  changes are compiled and reviewed as CIL, and the Enforcing flag stays
  on in every recorded verification.
- **Verify:** the specific call succeeds, Enforcing stays on, and no
  broader rule was introduced. Re-check after image integration: a rule
  present in a live module is not the same as a rule present in the image
  recipe.
- **Project evidence:** the battery-reading rules of the old
  xmos_settings_trial module were missing from the new image's policy
  recipe; the live rule was verified separately and then added to
  rom_bake.sh policy, with Enforcing on (rom-gerileme-2026-12-15.md).

### Resource mismatch

- **Stage:** resource resolution at runtime or overlay install.
- **Sources:** logcat resource/AssetManager warnings, feature-specific
  tags.
- **Distinguish:** overlay not installed at all, installed but with a
  wrong target package or wrong priority, versus present and correct but
  the code reading a different identifier.
- **Trace:** verify the overlay's target and its enabled state, then the
  resolved value. Note the property-read-in-constructor trap recorded in
  TROUBLESHOOTING.md (brightness): a configuration read once in a
  constructor is not updated by changing the property later, so the
  configuration must be in place before the component starts.
- **Verify:** the intended resource value is observed at the point of
  use, not just in the overlay.

### APK signature mismatch

- **Stage:** package install, scan or update.
- **Sources:** PackageManager install results, package scan logs.
- **Distinguish:** genuine cryptographic mismatch (re-signing failed or
  keys differ) versus shared-UID/platform-signature conflicts, versus a
  reused ZIP with an old signature block.
- **Trace:** check which signature the platform requires (shared UID and
  signature permissions are per-application decisions), and confirm that
  repackaging alone never produces a valid signature (TROUBLESHOOTING.md).
  The QESD donor APK, signed with the Infinity X platform key and sharing
  android.uid.system, cannot install on the One UI platform - that is a
  verified cause, not a guess (QESD.md).
- **Verify:** the package installs and its privileged/signature
  permissions resolve; passing package scanning alone is not the
  verification target.

### Privileged permission denial

- **Stage:** package grant at install/first boot.
- **Sources:** privapp-permissions denial log lines.
- **Distinguish:** permission absent from the allowlist versus
  allowlisted for the wrong package path versus denied because the
  package is not privileged at all (wrong image location).
- **Trace:** compare the denied list with the package's
  privapp-permissions entry and its installed path. One
  real-call test at a time; grants verified for one feature do not carry
  to siblings.
- **Verify:** the feature that needed the permission completes its flow
  in Enforcing mode.

### init service failure

- **Stage:** init service lifecycle.
- **Sources:** init's own log lines: start attempts, exit codes, `onrestart`
  fan-out.
- **Distinguish:** immediate exit (bad executable, missing library),
  crash loop (repeating starts), and blocked-on-dependency (running but
  never ready). An important project lesson: restarting one service can
  restart others. Restarting servicemanager made init re-run the
  main/hal/early_hal classes, which is why an unrelated attempt broke
  audio boot (qesd-bridge-trial-2026-12-15.md).
- **Trace:** read the service's rc definition, then its exit code, then
  its first log line after start.
- **Verify:** the service reaches its ready state across a normal reboot
  without manual intervention.

### Dynamic partition size problems

- **Stage:** fastbootd write.
- **Sources:** fastboot output stages (`Resizing`, `Sending`, `Writing`),
  `partition-size` queries, `snapshotctl dump`.
- **Distinguish:** image larger than the partition group's free space
  versus a snapshot in `merging` state versus flashing into the wrong
  slot.
- **Trace:** record the three partition sizes before writing, shrink
  others first when needed, and never write after a `FAILED` stage result.
- **Verify:** all writes report `OKAY` in every chunk, sizes read back
  match the images, and `snapshot-update-status: none` was confirmed
  before starting (FLASHING.md sections 2.1-2.4).

## 3. From error message to root cause to verified fix

The working loop this project follows:

1. **Capture the failure in its own words.** The fatal exception, the
   tombstone frame, the exact repeated init line. One canonical record,
   never a paraphrase.
2. **Locate the code.** Decompile the owning artifact (baksmali for DEX,
   objdump for native) and find the exact method named in the record.
   Nothing is guessed: patch_knox.py's docstring states "each located in
   smali first".
3. **Ask what the remote side has.** Almost every guest failure is a
   Samsung expectation meeting a non-Samsung provider. The root cause is
   usually not the crashing line; it is the difference between the two
   sides of the call.
4. **Choose containment or adaptation, never deletion of a check.**
   Patch the caller so the unsupported dependency is handled by design,
   with the original path preserved where the dependency exists.
5. **Verify by boot and by feature.** Boot completed, Enforcing on,
   stable system_server/audioserver PIDs, empty crash buffer, then the
   actual feature exercised. Record which verification was NOT done.
6. **Repeat under the same conditions.** A fix proven once is a trial; a
   fix proven on the next normal boot with the same test is a result.

The three cases below are recorded failures from patch_services.py
comments (all dated 2026-12-12), presented as diagnosis narratives.

### 3.1 CameraServiceWorker phase-600 ParcelFormatException

- **Symptom:** system_server died at a boot phase, repeatedly, before the
  boot completed.
- **Record:** the fatal exception pointed at
  `com.samsung.android.camera.CameraServiceWorker.onBootPhase` while
  handling phase 600.
- **Trace:** phase 600 registers a CameraManager availability callback.
  The callback body calls a Samsung-only `ICameraService` transaction
  (`isHiddenIdPermittedPackage`). The guest's cameraserver is the host's
  (HyperOS) implementation, which does not know that transaction code, so
  the unmarshalling failed with a ParcelFormatException and the uncaught
  exception killed system_server (seventh takeover).
- **Root cause (verified):** a Samsung-only transaction crossing a Binder
  interface whose remote side is not Samsung.
- **Fix:** the original `onBootPhase` method was renamed and a wrapper
  method under the original name now calls it inside try/catch, logging
  "CameraServiceWorker boot phase failed on the host cameraserver;
  continuing" on failure. The original behavior is preserved whenever the
  call succeeds; only the unsupported transaction is contained.
- **Verification:** subsequent boot phases passed with system_server
  alive; camera preview verification was recorded separately in
  gunluk-kullanim-dogrulama.md.

### 3.2 lmkd-wait watchdog kill

- **Symptom:** on an application-not-responding event, system_server was
  killed by the watchdog 68 seconds later, with no Java exception to
  explain it.
- **Record:** the ANR dump path dumps ActivityManagerService while holding
  the AMS lock; the lmkd section of the dump waits for a reply that never
  arrives.
- **Trace:** Samsung's `dumpLmkLocked` issues Samsung-specific lmkd
  commands (codes 100 through 104). The guest talks to the host's lmkd,
  which never answers that request. The dump thread waits forever, the
  AMS lock stays held, other binder threads queue behind it, and the
  watchdog kills system_server (twenty-first takeover).
- **Root cause (verified):** a blocking diagnostics call against a peer
  that never implements it, executed while holding a global lock.
- **Fix:** `dumpLmkLocked` now returns immediately; only the lmkd part of
  the dump is lost. The complementary runtime patch keeps priority
  communication on the standard AOSP `LMK_PROCPRIO` command and omits the
  Samsung-only commands entirely (patch 19 in patch_services.py).
- **Verification:** further ANR dumps completed without a watchdog kill;
  the verification notes record that this preserves diagnostics of
  everything except the lmkd section.

### 3.3 UsbGadget re-enumeration freeze

- **Symptom:** at boot completed, the whole phone froze - no panic, no
  Java exception, repeatedly across many attempts (thirteenth to
  twentieth takeovers).
- **Trace (first attempt, wrong):** UsbDeviceManager re-applies USB
  functions through the gadget HAL at boot completed; the host HAL resets
  the gadget, USB re-enumerates under adb, and the IPA GSI channels behind
  it fail to stop. The first candidate stopped the HAL instead. That left
  UsbService waiting at boot completed and the watchdog killed
  system_server (twenty-second takeover): the freeze was traded for a
  different kill.
- **Root cause (verified):** the guest may not reconfigure the host's USB
  gadget at all - neither resetting it nor tearing down the HAL that owns
  it. The host's init keeps owning the USB configuration.
- **Fix:** `UsbGadgetAidl.setCurrentUsbFunctions` now answers for the HAL
  locally by invoking the success callback (`setCurrentUsbFunctionsCb`)
  without ever calling the HAL. The guest is told every change succeeded;
  actual USB configuration remains the host's.
- **Verification:** boots past boot completed with a stable adb
  connection; the freeze did not recur. The companion case is patch 10:
  the guest no longer sets the host's `sys.boot_completed` properties at
  all, because the host re-runs every boot-completed init action on each
  set (twenty-seventh takeover).

### 3.4 What the three cases have in common

| Case | Symptom location | Actual root cause | Fix location |
| --- | --- | --- | --- |
| CameraServiceWorker | crash in system_server | Samsung-only transaction on host cameraserver | caller containment (try/catch) |
| lmkd dump | watchdog kill, no exception | blocking call on a peer that never replies, under a lock | caller containment (skip section) |
| UsbGadget | silent freeze | guest reconfiguring host-owned USB state | caller adaptation (local success answer) |

In all three, the log pointed at the symptom, and the root cause was
found only after asking what the *other side* of the call is. None of the
fixes touched a vendor binary, a check, or a security decision.

## 4. Suppressing an error versus fixing its cause

The difference is not moral; it is mechanical:

- **Suppressing** makes the error message stop. The condition stays.
  Useful when the condition is verified to be harmless and the noise
  itself causes harm.
- **Fixing** makes the condition impossible or handled by design.
  Usually more work; always the goal when the condition has functional
  consequences.

Real examples from this project, both directions:

1. **Adapted call, not disabled feature (fix).** Samsung's
   `AudioStreamUtils.getActiveStreamTypeInternal` expects a bitmask from
   the Samsung-specific `l_stream_active` response. The guest's audio
   policy returns an empty string, and the old error path treated that as
   an accessibility-channel mask. The fix (`--active-stream-only` in
   patch_services.py) does not drop the Samsung read: when the response
   is empty, null or non-numeric, it builds the same mask through the
   standard `AudioSystem.isStreamActive` path, preserving Samsung's
   selection priority. The feature works through the adapted call
   (qesd-ve-ses-kanali.md).
2. **Restarting servicemanager: suppression that created a new failure
   (abandoned).** A servicemanager restart forced the QESD interface to
   register and silenced the "VINTF missing" rejections, but init re-ran
   the main/hal/early_hal service classes and audio boot blocked:
   audioserver ran while `media.audio_flinger` and `media.audio_policy`
   never registered. The correct fix is that the VINTF manifest exists in
   the image before servicemanager's first read (QESD.md,
   qesd-bridge-trial-2026-12-15.md).
3. **Health check change that does not hide errors (documented
   boundary).** The audio and backlight health scripts stopped requiring
   an empty crash buffer, because an unrelated Samsung USB-helper fault
   (`pthread_mutex_lock` FORTIFY report) was suspending working fixes.
   The known-buffer-entry condition was replaced with the checks that
   actually matter (system_server/audioserver PID stability, service and
   resource verification), and unrelated entries are still recorded to
   boot-crash.log. The doc explicitly states this does not hide the
   error; it prevents an unrelated known fault from disabling verified
   fixes (qesd-bridge-trial-2026-12-15.md).
4. **Local answer versus real implementation (containment with declared
   limits).** The Knox status fix answers Samsung integrity queries
   locally with healthy values; TEE, attestation and Samsung Pay hardware
   paths are untouched, and the limitation is stated in the same breath
   (patch_knox.py, knox-error-fix.md). This is containment of an
   unsupported hardware dependency, not a claim that the hardware
   feature exists.
5. **Test flag handling (correct suppression pattern).** The trial module
   changes its `armed` flag to `used` before binding and a normal reboot
   without re-enabling applies nothing. Suspension flags
   (`repeat-suspended`, `pending`) are read, not deleted: TROUBLESHOOTING.md
   forbids deleting a protection flag without understanding which failure
   triggered it. Silencing the flag would be suppression; reading it is
   diagnosis.

Test to apply before shipping any suppression: write down, in one
sentence, what condition the suppression leaves behind and why that
condition is acceptable. If that sentence cannot be written, the change
is a fix candidate, not a suppression.
