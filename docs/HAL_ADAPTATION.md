# HAL and OEM service adaptation guide

This document records how the One UI 8 userland (Samsung SM-S911B donor,
S911BXXS9EZCI) was adapted to the Infinity X 3.12 device and vendor tree of
the POCO F7 (onyx) at every hardware and service boundary. It exists because
most port failures in this project were not framework bugs but HAL-boundary
contract mismatches, and each one had to be diagnosed and fixed separately.

Evidence tags used below:

- **Verified on physical device** — observed on the POCO F7 in a recorded
  session.
- **Verified from source code** — read in donor/target binaries or smali.
- **Documented historical result** — recorded in project notes or logs, not
  re-verified in this writing.
- **Not tested** — known open item.

Related documents: [HANDOVER.md](HANDOVER.md), [QESD.md](QESD.md),
[TROUBLESHOOTING.md](TROUBLESHOOTING.md).

## General theory: why a system-partition-only port never fully works

### The Binder service mesh is a three-way contract

An OEM framework is compiled against a specific set of HAL services. Each
HAL interaction involves three parties: the client (framework or app code),
servicemanager (which resolves names and polices registration) and the
vendor process that serves the interface. Replacing `system`,
`system_ext` and `product` replaces only the client side. The vendor side
of the onyx device still serves Qualcomm/Xiaomi interfaces, and the donor's
Samsung interfaces simply do not exist: the onyx host serves zero
`vendor.samsung.*` HALs (see `docs/samsung_katmanlari.md`, Verified from
source code via live service-list capture). Every Samsung-specific request
must therefore be redirected to an AOSP/Qualcomm equivalent, bridged, or
explicitly accepted as absent.

### Interface descriptors and transaction codes

AIDL generates a stable interface descriptor string ("pkg.IFoo") and
per-build transaction codes for each method. The descriptor string is
usually shared between OEMs when the interface is a Samsung extension of an
AOSP interface, which makes failures silent: a call to the "same" interface
lands on a different method number. Case (a) is the canonical example:
Samsung's AudioService calls `getPermissionController` with transaction
code 0x68 while the Infinity X audioserver serves it at 0x71. No
descriptor check fires; the call simply misbehaves. Transaction codes are
not portable across OEM builds, ever.

### Instance names and VINTF manifests

HAL instances are addressed as `pkg.IFoo/instance` (for example
`vendor.qti.qesdsys.IQesdSys/default`). Registration of a HAL instance is
refused by servicemanager unless a VINTF manifest declares it. Symmetrically,
framework code that waits for a HAL uses `ServiceManager.waitForService`,
which blocks forever when nothing will ever declare or register the name.
This project solved the blocking side with a `waitForService` wrapper that
falls back to `checkService` for instances the manifest does not declare
(patch step 3, Verified from source code), and the registration side is the
subject of case (h).

### Servicemanager reads its manifest once

The VINTF manifest is consumed when servicemanager starts. A manifest
fragment added later (for example by a KernelSU module at post-fs-data) is
seen by `vintf fm` but not by the already-running servicemanager, and init
restarts of servicemanager cascade into `main`, `hal` and `early_hal`
class restarts that break audioserver, NFC and network boot. Case (h)
proved both halves of this experimentally. Conclusion: any HAL instance the
port needs must be declared in the image that boots, not layered on top.

### Linker namespaces and client ABI

Vendor HALs are reached not only by Binder but by shared libraries with
their own symbol sets and AIDL conversion helpers. The audio stack is the
extreme case: `libaudioclient.so`, `libaudioflinger-aidl-cpp.so`,
`libaudiopolicy-aidl-cpp.so` and the AIDL conversion libraries differ
between the donor and target, and the audioserver binary itself was
different. The working configuration on this device is the Infinity X
audioserver (`system_ext/lib64/hw/ix`) together with a matched set of One
UI client libraries baked into the system image; the two halves must be
carried together or audio regresses (crackling, per HANDOVER.md, Verified
on physical device). During the historical takeover stage this was bridged
with "hostabi" remap libraries that renumbered individual transactions;
those are dropped in the ROM stage because the audioserver recipe changed.

### SELinux is part of the interface

Enforcing SELinux is a design goal of this port, not an obstacle to be
disabled. Two classes of policy work recur:

1. The port's own adapted components need grants the donor policy never
   expressed, because the donor read Samsung hardware instead — case (i),
   where adapted Samsung Settings reads Xiaomi's `vendor_sysfs_xm_power`
   sysfs label.
2. Policy compilation itself is a contract: onyx `vendor_sepolicy` uses
   permission statements Samsung's platform policy lacks, so
   `plat_sepolicy.cil` is recompiled from a class-corrected source
   (`tools/rom_bake.sh`, Verified from source code).

### Signature, shared UID and permission layers

Many vendor clients and system services are guarded by platform signature
or shared UIDs. The Infinity X QESD APK shares `android.uid.system` and is
signed with the Infinity X platform key; the One UI platform key differs,
so the APK cannot simply be installed (see QESD.md). Loosening signature
checks was explicitly rejected. Where a ported app needs a runtime
permission the donor got by default (case references in HANDOVER: camera
foreground service in-call), the permission must be granted or baked into
the permission recipe explicitly.

### Properties and sysfs as low-coupling channels

Where the donor/target coupling is a one-way configuration rather than a
Binder call, a system property or a sysfs read is the cheapest channel:
`ro.vendor.display.hwc_set_backlight=1` (case f), 
`xmos.audio.communication_strategy` (case e), and the Xiaomi power sysfs
nodes (case i). Properties have their own trap: flags read once in a
service constructor must be set before that service starts (case f).

### The adaptation decision ladder

For every donor HAL touchpoint, in order of preference:

1. **Redirect to the AOSP standard path** the vendor already serves — the
   preferred outcome (telephony case j: `radio.sim` instead of
   `ISehRadioSim`).
2. **Bridge**: adapt the client minimally so it speaks to the target's
   existing service (health bridge, case references in patch step 1;
   battery sysfs, case i).
3. **Translate values**: convert donor-only enums, formats and parameters
   into target-legal ones at the client boundary (cases b, c, e).
4. **Stub or skip**: answer locally or skip a feature when the hardware
   does not exist, preserving original permission checks (patch steps
   5, 7, 9; Knox is out of scope by project rule).
5. **Accept absence and stop the retry loop**: quantify the retry load and
   never let a missing optional service block boot (case h, SpqrService
   retry spacing in patch step 20).

## Case studies

Each case follows the same 17-field template.

### Case (a): audio permission-controller transaction code mismatch

1. **Problem definition.** Samsung's AudioService obtains its native audio
   permission controller from audioserver through the
   `android.media.IAudioPolicyService` interface, then pushes every app's
   UID and permission data into audioserver through the returned
   controller. On the port, that handshake fails because the two sides
   number the same method differently.
2. **User-visible symptom.** Every guest `AudioRecord` start was refused
   with `EX_SECURITY`; the Samsung Camera app died at launch. Microphone
   access was unusable in all apps. (Documented historical result,
   2026-12-13.)
3. **Technical error.** Samsung AudioService issues the
   `getPermissionController` call with Samsung's transaction code 0x68;
   the Infinity X audioserver numbers `getPermissionController` at 0x71.
   The descriptor string matched, so no descriptor-level error surfaced —
   the wrong code simply did not fetch the controller.
4. **Root cause.** AIDL transaction codes are per-build artifacts. The
   donor and the target host evolved the same AOSP interface independently,
   and the method ordering drifted.
5. **What the donor expects.** The audioserver answers
   `getPermissionController` at Samsung's code and returns an
   `INativePermissionController` binder that accepts per-app UID and
   permission updates.
6. **What the target provides.** The same interface, same descriptor, but
   `getPermissionController` served at code 0x71. (Verified from source
   code.)
7. **Sources inspected.** One UI `services.jar`
   (`AudioService$$ExternalSyntheticLambda19`, the permission-controller
   call site), the Infinity X audioserver transaction numbering, and
   `xmos/patch_services.py` step 17 comments.
8. **Methods tried.** Diagnosed from `AudioRecord` `EX_SECURITY` failures
   plus source inspection of both transaction tables; the fix was
   implemented as a helper that builds the raw Parcel transaction itself.
9. **Failed methods.** Not documented — no intermediate attempt (for
   example reordering the interface) is recorded before the helper.
10. **Current solution.** A new helper class (`XmosPermCtl`) performs the
    Binder transact explicitly with the host's code (0x71), reads the
    returned strong binder and wraps it as `INativePermissionController`.
    The AudioService call site is redirected to the helper. The original
    call sequence (writeInterfaceToken with the correct descriptor,
    readException, readStrongBinder) is preserved.
11. **Files changed.** `system/framework/services.jar` — the call-site
    lambda class redirected, plus one added helper class.
12. **Scripts/source.** `xmos/patch_services.py`, step 17 (PERMCTL class
    template and the call-site edit).
13. **Application method.** Run the patcher over the stock
    `services.jar`; bake the result into the system image as
    `system/framework/services.jar` (`tools/rom_bake.sh` performs the
    replace).
14. **Test method.** Launch Samsung Camera; record audio from an
    application; verify audioserver granted recording sessions.
15. **Verification status.** Verified on physical device: Samsung Camera
    previews and both cameras verified, and the built-in microphone
    produced 1,600 PCM samples in the daily-use test (2026-12-15).
16. **Known side effects.** The host transaction code is hard-coded in the
    helper and must be re-checked whenever the host audioserver build
    changes. The current image deliberately keeps the Infinity X
    audioserver and its matched client libraries; if a future image
    switches to the donor's own audioserver, this patch's premise changes
    and must be re-evaluated.
17. **Transferable lesson.** Never trust an AIDL transaction code across an
    OEM boundary even when the interface descriptor matches. Centralize
    raw host-side transactions in one helper so the codes can be re-derived
    and audited in a single place.

### Case (b): Samsung A2DP offload codec format

1. **Problem definition.** When a Bluetooth A2DP device connects,
   Samsung's `BtHelper.getCodec` reports the audio format carried in the
   device-connection-state update sent to the audio policy. Samsung builds
   use their own A2DP offload format; the target audio policy knows no
   such format.
2. **User-visible symptom.** Bluetooth audio was unavailable: after the
   headset connected, A2DP never became an output device, so media could
   not route to it. (Documented historical result, 2026-12-14.)
3. **Technical error.** `AudioSystem.setDeviceConnectionState` failed with
   `BAD_VALUE`. Samsung's `AUDIO_FORMAT_SEC_BT_A2DP_OFFLOAD` (0x200000)
   has no encoding in the AOSP AIDL format conversion used by the target
   policy.
4. **Root cause.** A donor-only audio format constant is not portable; the
   target audio policy rejects unknown formats outright instead of
   degrading gracefully.
5. **What the donor expects.** An audio policy that accepts the Samsung
   offload format and routes A2DP through Samsung's offload-capable BT
   audio path.
6. **What the target provides.** The AOSP audio policy manager with
   standard formats and a "bluetooth" HAL module that performs software
   A2DP encoding — the session type Samsung's BT stack opens.
7. **Sources inspected.** One UI `services.jar`
   (`com/android/server/audio/BtHelper.smali`, `getCodec` method) and the
   AOSP format table in the target policy conversion. (Verified from
   source code.)
8. **Methods tried.** Source comparison of the format constants; the
   documented fix changes the reported codec unconditionally.
9. **Failed methods.** Not documented — no attempt to teach the target
   policy the Samsung format is recorded.
10. **Current solution.** `BtHelper.getCodec` always returns
    `AUDIO_FORMAT_DEFAULT` (0). The audio policy then routes A2DP to the
    "bluetooth" software module. In the ROM recipe the software path is
    enforced by `xmos_bt.rc` (A2DP offload disabled); the Infinity X BT
    module alternative was tried and aborted boot into recovery, so it is
    gated behind `ONEUI_IXBT=1` only. (`tools/rom_bake.sh` comments,
    Verified from source code.)
11. **Files changed.** `system/framework/services.jar` (`BtHelper` codec
    branch), `system/etc/init/xmos_bt.rc` added.
12. **Scripts/source.** `xmos/patch_services.py` step 25 and
    `--btcodec-only`; `tools/rom_bake.sh` system section.
13. **Application method.** Patch `services.jar` and bake; the Bluetooth
    vendor XML carried by the audio trial module is an independent vendor
    configuration and is not part of the system candidate tree.
14. **Test method.** Pair a headset, confirm automatic reconnection, play
    a 48 kHz PCM sample to the Bluetooth output, exercise AVRCP volume and
    media commands.
15. **Verification status.** Verified on physical device: automatic
    connection, A2DP media output, volume control and four AVRCP media
    commands confirmed in the daily-use session (2026-12-15). One earlier
    session ended with the headset disconnecting about five seconds after
    connect (Documented historical result); cause not established.
16. **Known side effects.** A2DP audio runs software-encoded (offload
    disabled), so the power-efficient hardware path is not used; the
    battery cost was not measured. Unknown whether the vendor offload HAL
    could support the Samsung format later.
17. **Transferable lesson.** Donor-only enums and format constants must be
    translated to AOSP-equivalent values at the client boundary; the
    target policy will not degrade gracefully for unknown values.

### Case (c): STREAM_MUSIC fine volume parameter ignored

1. **Problem definition.** Samsung's `AudioService.VolumeStreamState`
   sends per-device volume for STREAM_MUSIC only through the
   `l_volume_fine_key` audio-policy parameter; it skips the standard
   `setStreamVolumeIndex` call in that branch.
2. **User-visible symptom.** Media played at volume index 0 (effectively
   minus-infinite dB, i.e. silence) regardless of the volume slider or
   keys. (Documented historical result, 2026-12-14.)
3. **Technical error.** The host audio policy config ignores
   `l_volume_fine_key`, so the value Samsung wrote never reached any
   volume curve; music stayed at index 0.
4. **Root cause.** The fine-volume parameter is an OEM contract between
   Samsung's AudioService and Samsung's audio policy configuration. The
   target policy has no such parameter, so the exclusive transport for
   music volume was a no-op.
5. **What the donor expects.** An audio policy configuration that parses
   `l_volume_fine_key` and derives per-device volume from it.
6. **What the target provides.** The standard
   `setStreamVolumeIndex`/`setDevicesVolume` path that AOSP and this
   vendor support.
7. **Sources inspected.** One UI `services.jar`
   (`AudioService$VolumeStreamState`, the fine-volume branch). (Verified
   from source code.)
8. **Methods tried.** Source inspection of the branch; the fix redirects
   the branch.
9. **Failed methods.** Not documented — no attempt to add parameter
   parsing to the target policy is recorded.
10. **Current solution.** The branch condition is made unconditional
    (tagged `xmos_music_volume` in the patcher) so `setStreamVolumeIndex`
    is always used for STREAM_MUSIC.
11. **Files changed.** `system/framework/services.jar`
    (`AudioService$VolumeStreamState`).
12. **Scripts/source.** `xmos/patch_services.py` step 24 and
    `--volume-only`.
13. **Application method.** Patch and bake `services.jar`.
14. **Test method.** Change the media slider and volume keys, play PCM
    tests on speaker, earpiece (call volume), notification, ring and
    Bluetooth outputs and confirm the levels follow the slider.
15. **Verification status.** Verified on physical device: the user
    confirmed two-way call audio with volume control on earpiece, speaker
    and Bluetooth, and the PCM stream tests for media, notification, ring
    and system sound passed (2026-12-15).
16. **Known side effects.** Per-device fine volume granularity is lost;
    Samsung's per-device volume curves no longer apply. Whether the
    audible curve difference matters was not evaluated. Not documented.
17. **Transferable lesson.** An OEM parameter consumed by the vendor audio
    policy configuration is part of the vendor ABI just like a Binder
    method; audit which parameters the target policy config actually
    understands before trusting client-side calls that rely on them.

### Case (d): receiver-export compat crash (BroadcastController,
HeadsetService)

1. **Problem definition.** Samsung's Bluetooth and Telecom system apps
   register broadcast receivers for Samsung-specific actions without the
   Android 14+ `RECEIVER_EXPORTED`/`RECEIVER_NOT_EXPORTED` flags. One UI
   exempts its own system apps from the compat check through its own
   protected-broadcast list, which the ported framework configuration does
   not carry.
2. **User-visible symptom.** The Bluetooth process crashed at startup, so
   the whole Bluetooth stack was unavailable. (Documented historical
   result, 2026-12-14.)
3. **Technical error.** `com.android.bluetooth` crashed in
   `HeadsetService.<init>` during receiver registration: the
   receiver-export compat change treated the unflagged registration as an
   error.
4. **Root cause.** One UI's compat-change exemption depends on donor-only
   framework configuration (protected-broadcast declarations for Samsung
   actions) that the grafted system does not reproduce for this vendor.
5. **What the donor expects.** A framework compat configuration marking
   the Samsung system actions (and their system-UID registrants) exempt
   from the export requirement.
6. **What the target provides.** Stock AOSP compat behavior: registrations
   without an export flag are refused for apps targeting the new
   behavior.
7. **Sources inspected.** One UI `services.jar`
   (`com/android/server/am/BroadcastController.smali`, the compat-change
   evaluation around the receiver flag check) and the crash stack in the
   boot log. (Verified from source code for the code path; Documented
   historical result for the crash.)
8. **Methods tried.** Traced the registration crash to the compat check
   and implemented a UID-scoped exemption.
9. **Failed methods.** Not documented — no attempt to reconstruct
   Samsung's protected-broadcast list is recorded.
10. **Current solution.** The compat-change result is forced to "disabled"
    for system UIDs (UID < 10000), restoring pre-Android-14 behavior for
    system apps only. Third-party apps keep the full check.
11. **Files changed.** `system/framework/services.jar`
    (`BroadcastController`).
12. **Scripts/source.** `xmos/patch_services.py` step 23 and
    `--receiver-only`.
13. **Application method.** Patch and bake `services.jar`.
14. **Test method.** Boot with Bluetooth enabled; confirm HeadsetService
    starts without a process crash; then connect a headset and exercise
    audio (case b's test).
15. **Verification status.** Verified on physical device for the outcome:
    Bluetooth A2DP media, automatic reconnect and call SCO audio were
    verified in later sessions after this fix.
16. **Known side effects.** All system-UID apps (UID < 10000) keep pre-U
    receiver export behavior, which is a deliberate loosening scoped to
    system processes; app-side checks are untouched. Unknown whether any
    other Samsung system app still relies on the missing
    protected-broadcast list for non-registration purposes.
17. **Transferable lesson.** Donor frameworks carry compat-change
    allowlists tied to donor-only protected broadcasts. Audit receiver
    registrations of donor system apps early, and scope any compat
    relaxation narrowly (by UID) so third-party apps are unaffected.

### Case (e): call routing strategy
(AudioDeviceBroker initRoutingStrategyIds + xmos.audio.communication_strategy)

1. **Problem definition.** Samsung's AudioDeviceBroker derives
   communication routing strategy IDs by enumerating them natively from
   the audio policy (`initRoutingStrategyIds`). On the port the native
   enumeration does not yield the Samsung strategy set, leaving
   `mCommunicationStrategyId` unset; separately, Samsung Telecom announces
   calls with a Samsung-only `AudioManager.setParameters` dialect that the
   Qualcomm audio HAL does not act on.
2. **User-visible symptom.** In the documented failure, a call connected
   with no microphone and no earpiece audio. (Documented historical
   result, 57th takeover.)
3. **Technical error.** Without a communication strategy ID the broker
   cannot apply device-role changes for communication use; and the
   Samsung `g_call_sim_slot=0xNN` / `g_call_state=N` parameters were
   ignored by the Qualcomm HAL, which only acts on
   `vsid=..;call_state=..`.
4. **Root cause.** Three coupled layers diverge: the client-side strategy
   enumeration, the audio policy's strategy table, and the HAL's parameter
   dialect.
5. **What the donor expects.** Samsung's own audio policy enumerating
   Samsung routing strategies, plus a HAL honoring Samsung's call
   parameter dialect.
6. **What the target provides.** The Qualcomm policy/HAL dialect
   (`vsid`, `call_state`) and an AOSP-style strategy model; native
   Samsung enumeration is unavailable. (Verified from source code via the
   patch conditions.)
7. **Sources inspected.** One UI `services.jar`
   (`AudioDeviceBroker.smali`, `initRoutingStrategyIds`),
   `xmos/patch_callaudio.py` header, and project state notes
   (`docs/PROJE_DURUMU.md`, `docs/ONEUI_TAKEOVER_KAYIT.md`).
8. **Methods tried.** During the takeover stage, "hostabi" remap libraries
   translated audio-policy transactions
   (`set/removeDevicesRoleForStrategy` codes 0x56/0x57 to the host's
   0x5f/0x60); the broker was patched to accept an explicit strategy ID
   from a property; and a framework-level translation of Samsung call
   parameters into the Qualcomm dialect (`XmosCallAudio`) was applied.
9. **Failed methods.** The hostabi remap libraries were dropped in the ROM
   stage: they existed to let One UI code talk to the Infinity X
   audioserver, and the current ROM recipe replaces the audioserver and
   client library set wholesale instead (`tools/rom_bake.sh`, Verified
   from source code). In-call speaker routing in the ROM configuration
   still required re-testing at the time of that note.
10. **Current solution.** Two parts: (1) `initRoutingStrategyIds` is
    patched so that when native enumeration leaves the strategy ID unset,
    the property `xmos.audio.communication_strategy` (default -1) is read
    and used; (2) the property is set to 1 by the ROM recipe
    (`tools/rom_bake.sh`), by `xmos/xmos_props.sh` and by the
    `tools/oneui_ix_audio` module in the takeover stage. The call
    parameter translation lives in `patch_callaudio.py` for the framework.
11. **Files changed.** `system/framework/services.jar`
    (`AudioDeviceBroker`); framework.jar call-audio translation; the
    property in the ROM build props / module props.
12. **Scripts/source.** `xmos/patch_services.py` step 22;
    `xmos/patch_callaudio.py`; `xmos/xmos_props.sh`;
    `tools/oneui_ix_audio/post-fs-data.sh`; `tools/rom_bake.sh`.
13. **Application method.** Patch `services.jar`, apply the call-audio
    framework pass, and set the property in the image (or via the trial
    module before it is baked).
14. **Test method.** Make a real call and verify two-way audio and volume
    on earpiece, speaker and Bluetooth SCO; confirm the broker log shows
    the configured strategy being used.
15. **Verification status.** Verified on physical device: two-way call
    audio over earpiece, speaker and Bluetooth with volume control was
    confirmed by the user (2026-12-15). Whether the property fallback is
    still required in the current ROM audioserver configuration, and
    whether dynamic strategy changes behave, are Not documented — open.
16. **Known side effects.** A fixed strategy ID may not fit every device
    or call configuration; a wrong value risks misrouting call audio. The
    parameter translation is tied to the Qualcomm HAL dialect and must be
    revisited if the audio HAL pairing changes.
17. **Transferable lesson.** Audio call routing spans client code, policy
    strategy tables and HAL parameter dialects. Change and test them as a
    set, and re-test per architecture stage: a fix proven against one
    audioserver pairing does not carry over to another automatically.

### Case (f): HWC direct backlight path
(ro.vendor.display.hwc_set_backlight=1)

1. **Problem definition.** The Samsung brightness target calculation ran,
   but moving the manual brightness slider did not change the physical
   panel backlight. The port needed the Xiaomi Composer's optional HWC
   direct backlight path enabled.
2. **User-visible symptom.** The brightness bar moved but the screen
   stayed at the same physical brightness.
3. **Technical error.** The framework's brightness target and Xiaomi's
   `brightness_clone` target were not the same measurement as the panel
   output, and the standard `brightness` sysfs node was read-only (fd59)
   until the Composer opened it writable (fd48) with the HWC path flag
   set.
4. **Root cause.** The Samsung display path expects its own backlight
   channel; on this device the physical backlight is only reachable
   through the Composer's HWC direct path, which is gated by the property
   `ro.vendor.display.hwc_set_backlight` read once in the Composer's
   constructor.
5. **What the donor expects.** A Samsung display HAL backlight path
   (together with Samsung-only display quality services, which are
   separately skipped).
6. **What the target provides.** Xiaomi Composer (`libsdmdal`) with an
   optional direct-HWC backlight mode, the `brightness_clone` node, and
   the `brightness` node — the latter writable only with the flag
   enabled.
7. **Sources inspected.** Device node state during boot (open file
    descriptors of the Composer, panel brightness values), boot logs, and
    `docs/backlight-hwc-2026-12-15.md`. (Verified on physical device for
    the node observations.)
8. **Methods tried.** A one-boot trial module
   (`tools/oneui_backlight_trial`) applies the property at post-fs-data,
   verified to run while the Composer was not yet started (composer state
   empty at that point, property 1 at boot complete), with a verified
   `libsdmdal` SHA-256 pinned in the module.
9. **Failed methods.** Setting the property after the Composer is
   installed does not update the flag read in the constructor — the
   property must be in place before the feature Composer starts
   (Documented historical result; see TROUBLESHOOTING.md).
10. **Current solution.** The property is applied before Composer start.
    The source module now carries repeat/pending boot protection and a
    health script; a separate candidate path bakes the property into the
    vendor `build.prop`, which would make the module redundant — that has
    to be verified on a candidate boot (HANDOVER.md).
11. **Files changed.** The property value (module-controlled for now; not
    yet confirmed inside the vendor image); trial module scripts under
    `tools/oneui_backlight_trial`.
12. **Scripts/source.** `tools/oneui_backlight_trial` (post-fs-data and
    service scripts, armed/repeat/pending guards, health script).
13. **Application method.** One-boot module with the armed flag, or the
    repeat option for repeated boots; rollback is the module's pending
    guard falling back to the original images. The property is not
    written to persistent storage by the module.
14. **Test method.** Move the manual brightness slider and observe the
    physical panel; separately test AOD, wake-up and auto brightness —
    each path is a different measurement.
15. **Verification status.** Verified on physical device: manual
    brightness changed the panel; the AOD clock appeared, the screen woke,
    and manual brightness worked after wake; new-crash count 0
    (2026-12-15). Auto brightness dynamic tracking is still open — a
    19:54 auto test showed no change to the user and is unresolved;
    the user deferred further auto-brightness work.
16. **Known side effects.** The flag is read once per boot, so any future
    image embedding the property must guarantee ordering; the trial
    module and a baked property could coexist harmlessly but should be
    de-duplicated after verification. Fingerprint-unlock behavior was not
    re-tested in this context.
17. **Transferable lesson.** Some vendor flags are consumed in a service
    constructor and never re-read; boot order is part of the interface.
    Treat "the node became writable" as an intermediate observation, not
    as proof — the panel itself must confirm.

### Case (g): light-event clock (elapsedRealtime/uptime discrepancy)

1. **Problem definition.** The automatic-brightness controller's
   `mLastObservedLuxTime` ran roughly 15 minutes ahead of the device's
   real clock, corrupting the controller's time-based short-term model.
2. **User-visible symptom.** Automatic brightness stayed at the lowest
   level; the learned short-term preference mapped a real 26.9 lx reading
   to brightness 0. (Documented historical result, 2026-12-15.)
3. **Technical error.** `SensorEvent.timestamp` is an elapsed-since-boot
   (elapsedRealtime-domain) nanosecond value; the Samsung code converted
   it with a NANOSECONDS-based conversion consistent with the donor's
   controller, while the ported controller logic compares against
   `SystemClock.uptimeMillis`, which excludes deep-sleep time. Events
   therefore appeared in the future relative to the controller's clock.
4. **Root cause.** A clock-domain mismatch between the sensor event base
   the donor code assumed and the uptime-based bookkeeping of the
   controller.
5. **What the donor expects.** The donor's own controller time base, which
   its conversion matches.
6. **What the target provides.** The AOSP
   `AutomaticBrightnessController` semantics based on `uptimeMillis`.
7. **Sources inspected.** One UI `services.jar`
   (`AutomaticBrightnessController.onSensorChangedInternal`), verified by
   a dexdump checksum check on the device. (Verified from source code.)
8. **Methods tried.** An instruction-level patch
   (`xmos/patch_brightness_clock.py`) replaces the single time conversion
   inside `onSensorChangedInternal` with `SystemClock.uptimeMillis()`,
   preserving code length and all other instructions; the DEX checksum is
   recomputed. The device-side dexdump checksum check passed.
9. **Failed methods.** The first generated `services.jar` prototype was
   never installed and must not be used; the correct artifact is the
   versioned `services-v2.jar` (Documented historical result). The
   earlier SDM/clone brightness-path review is a separate, still-open
   topic.
10. **Current solution.** The uptime conversion is in place. After the
    patch, `mLastObservedLuxTime` reads in the past, and after a screen
    off/on cycle it read 2972 ms prior. Hysteresis thresholds were left
    unchanged.
11. **Files changed.** `system/framework/services.jar`
    (`AutomaticBrightnessController`, one instruction triple).
12. **Scripts/source.** `xmos/patch_brightness_clock.py` (DEX-level
    patcher with dextool).
13. **Application method.** Applied to the device via the trial module
    (bind-mount with the `before-brightness-clock` backup of the JAR and
    checksums); rollback is copying the backup pair back and rebooting.
14. **Test method.** Read `mLastObservedLuxTime` after boot and after a
    screen off/on cycle; then physically change the ambient light and
    observe panel response.
15. **Verification status.** Verified on physical device for the clock
    value itself (timestamps in the past, healthy boot, crash buffer
    empty). The visual auto-brightness response and the physical panel
    reaction to light changes are Not tested — the user deferred; the
    dynamic auto-light tracking is explicitly not yet considered
    successful.
16. **Known side effects.** Auto brightness remains incomplete overall;
    hysteresis behavior is unverified. Not documented whether other donor
    time conversions elsewhere in the framework have the same domain
    mismatch (no audit recorded).
17. **Transferable lesson.** Sensor timestamps, controller bookkeeping and
    the clock domain they assume must agree. Verify by reading the
    controller's state fields directly; absence of errors is not proof
    that a time-based model is healthy.

### Case (h): QESD service binding (VINTF declaration, servicemanager
cache)

1. **Problem definition.** The Qualcomm vendor process
   `vendor.qesdk-securitymgr` repeatedly requests the system service
   `vendor.qti.qesdsys.IQesdSys/default`, which does not exist in the
   port, producing an endless init/service discovery retry loop. The
   goal was to bind the missing system service correctly, not to claim a
   performance gain.
2. **User-visible symptom.** None confirmed. In a normal boot with the
   module enabled, init logged about 1,332 QESD retry lines in roughly
   seven minutes; an earlier 33-minute session counted about 5,300
   failures with about 1.2 s of client CPU. No functional loss or battery
   impact was measured. (Documented historical result.)
3. **Technical error.** The trial bridge's registration of
   `IQesdSys/default` was rejected by servicemanager citing a missing
   VINTF declaration. Triage counts for the two clients: 822 init, 453
   libc and 454 binder-wait lines in the sampled log excerpt.
4. **Root cause.** The Infinity X component that would serve the
   interface (`FrameworksUtilsSysService.apk` registering it from
   `QesdkSysService.onCreate()`) and its VINTF manifest fragment
   (`vendor.qti.qesdsys.service.xml`) are both absent from the One UI
   system_ext tree. The APK also shares `android.uid.system` and is
   signed with the Infinity X platform key, which differs from the One UI
   platform key, so it cannot be installed as-is.
5. **What the donor expects.** An `IQesdSys/default` system service
   declared in the VINTF manifest and served by a system-UID process;
   vendor clients must also get correct results from their functional
   calls, not just a successful bind.
6. **What the target provides.** The Qualcomm vendor side
   (`vendor.qesdk-securitymgr`, the `IQesdhal` vendor service) running,
   with no system-side provider for `IQesdSys`.
7. **Sources inspected.** Infinity X
   `system_ext/app/FrameworksUtilsSysService/FrameworksUtilsSysService.apk`,
   `system_ext/etc/vintf/manifest/vendor.qti.qesdsys.service.xml`, the
   trial bridge `tools/qesd_bridge_trial/QesdBridge.java`, init and
   servicemanager boot logs with timestamps, and `docs/QESD.md`.
8. **Methods tried.** (1) Instantiate the original
   `QesdkSysServiceImpl(Context)` in a separate app_process with system
   UID, unmodified Binder interface. (2) Add the donor manifest as a
   read-only overlay at `system_ext/etc/vintf/manifest` via a post-fs-data
   module. (3) Read the manifest with `vintf fm` (it appeared). (4) Move
   the runtime files to a root:system 0750 directory under
   `/data/local/tmp/oneui_qesd_runtime` after an early attempt failed with
   ClassNotFoundException on `/data/adb` access. (5) After a user-approved
   single servicemanager restart, the interface actually registered
   ("service registered"; "Could not find qesdsys" matches 0 in the same
   window).
9. **Failed methods.** Servicemanager restart as an installation method:
   the batched restart re-launched the main/hal/early_hal init classes;
   audioserver was "running" but `media.audio_flinger` and
   `media.audio_policy` never registered, system_server's AudioService
   boot wait hung, and the NFC application and default network never came
   up. The method was abandoned. Also rejected: loosening signature
   checks, disabling VINTF checks, a fake-success service, and using the
   KernelSU SELinux domain as a production security domain.
10. **Current solution.** None in production. The trial module is
    disabled; the retry loop remains (its load is measured and bounded).
    The documented production requirements are: the manifest present in
    the image before servicemanager's first read; a dedicated security
    domain (never KernelSU); the APK's custom permission definitions and
    receivers examined; original permission checks and Binder stability
    preserved; and verification that vendor clients get correct results
    from actual calls, with audio, NFC, network and boot all passing on
    the same candidate.
11. **Files changed.** None in production images. The trial used a KernelSU
    module tree and a runtime directory on `/data`.
12. **Scripts/source.** `tools/qesd_bridge_trial` (QesdBridge.java);
    `release/OneUI-for-onyx/docs/QESD.md`; experiment notes
    `docs/qesd-bridge-trial-2026-12-15.md`.
13. **Application method.** For a future production attempt: bake the VINTF
    XML into the real system_ext image, run the bridge as a UID-1000
    process reading early-accessible read-only files, and integrate
    through the normal packaging flow — not by auto-starting a copied
    script.
14. **Test method.** Confirm the declaration via `vintf fm` and actual
    servicemanager registration, exercise vendor functional calls, and
    verify audio, NFC, network and boot on the same candidate.
15. **Verification status.** Documented historical result: registration
    was proven only through the restart experiment (which is itself
    unusable as a method). The production path is Not tested. HANDOVER.md
    lists QESD production integration as open.
16. **Known side effects.** The restart approach corrupts audio, NFC and
    network boot and must never be made permanent. The retry loop's log
    volume and small CPU cost are documented; no user-visible harm was
    measured, but the loop remains the production goal to terminate.
17. **Transferable lesson.** Servicemanager consumes the VINTF manifest
    once at startup: late overlay manifests cannot register HAL instances
    without restarting servicemanager, and that restart cascades through
    init's service classes and breaks unrelated subsystems. Any HAL
    instance a port depends on must be image-native from the first boot.

### Case (i): battery health via vendor_sysfs_xm_power SELinux rule

1. **Problem definition.** Adapted Samsung Settings reads battery health,
   capacity and cycle data directly from Xiaomi's `/sys/class/xm_power`
   sysfs nodes (labeled `vendor_sysfs_xm_power`) instead of a Samsung
   battery HAL. The SELinux rule allowing `system_app` to read those
   nodes was missing from the new image's policy recipe.
2. **User-visible symptom.** Battery health and cycle information was not
   readable in Settings until the rule was applied. (Documented
   historical result, 2026-12-15.)
3. **Technical error.** Read operations on `vendor_sysfs_xm_power` by the
   `system_app` domain were denied; the old `xmos_settings_trial` module
   had carried the rule, but the new image's SELinux recipe did not
   include it.
4. **Root cause.** When a donor app is re-pointed at target hardware, the
   SELinux grant the donor's policy expressed implicitly (via its own HAL
   and service labels) must be re-created explicitly in the port's own
   policy.
5. **What the donor expects.** Battery health data from Samsung's own
   health path (ISehHealth / BattUtils `bsoh` nodes), never needing
   direct vendor sysfs access from the app domain.
6. **What the target provides.** Xiaomi `xm_power` sysfs nodes carrying
   capacity, temperature, cycle count and charge protocol data, labeled
   `vendor_sysfs_xm_power`.
7. **Sources inspected.** `tools/oneui_settings_battery/sepolicy.rule`,
   `tools/oneui_daily_support/sepolicy.rule`, the CIL policy section of
   `tools/rom_bake.sh`, and `docs/rom-gerileme-2026-12-15.md`.
8. **Methods tried.** The rules were first applied live by the old trial
   module; then the same two rules were added to the ROM bake policy so
   the image carries them natively.
9. **Failed methods.** Not documented — no failed approach is recorded
   for this case; the module's automatic re-loading after a reboot was
   not re-tested that session.
10. **Current solution.** A minimal two-line policy is baked:
    `allow system_app vendor_sysfs_xm_power dir { search getattr }` and
    `allow system_app vendor_sysfs_xm_power file { read open getattr }`.
    The patched SecSettings APK (already in the image) reads the nodes.
11. **Files changed.** `tools/rom_bake.sh` (CIL policy section);
    `tools/oneui_settings_battery/sepolicy.rule`;
    `tools/oneui_daily_support/sepolicy.rule`; the adapted SecSettings
    APK in the system image.
12. **Scripts/source.** `tools/rom_bake.sh`; the KernelSU modules listed
    above.
13. **Application method.** The rule is part of the image's SELinux
    recipe at bake time; enforcement stays on (SELinux Enforcing was
    preserved).
14. **Test method.** Open the Settings battery screen and read health
    percentage, capacity and cycle count; confirm no avc denial for the
    label.
15. **Verification status.** Verified on physical device: Settings showed
    battery health 94%, capacity 6500 mAh and 346 cycles; the screen was
    verified after unlock; Enforcing remained on (2026-12-15).
16. **Known side effects.** The grant is read-only and narrowly scoped to
    the app domain (no write, no other domains). Samsung's own
    health-dependent indicators remain absent; the donor-side
    `[SS]BattUtils readNode ... bsoh` exceptions in the triage log
    (8 occurrences) reflect the missing Samsung path, not this rule.
    Broader battery-drain behavior Not documented.
17. **Transferable lesson.** Adapting a donor app to target hardware moves
    its data source across an SELinux label boundary. Every such
    re-pointing needs its own explicit, minimal grant in the port's
    policy — donor policy recipes will never carry it.

### Case (j): telephony shift from Samsung Seh SIM path to standard
radio.sim

1. **Problem definition.** Samsung's telephony-common talks to Samsung
   radio HAL extensions: `UiccController` requests SIM status through
   `vendor.samsung.hardware.radio` `ISehRadioSim` whenever the modem
   service is "default"; the SIM phonebook is read through the same HAL
   (`loadItemInPhoneBookStorageAll`), and Samsung Contacts sizes the SIM
   phonebook through `getUsimPBCapaInfo`, also on that HAL. None of these
   exist on the target.
2. **User-visible symptom.** Initially no SIM subscription and no mobile
   data (48th takeover); SIM contacts empty in Samsung Contacts while the
   SIM itself was visible; CS SMS failing (55th takeover); an IMS-related
   crash loop in `com.sec.imsservice` on empty PCO data (49th takeover).
3. **Technical error.** `RADIO_NOT_AVAILABLE` replies from the missing
   Seh HALs; the SIM account stuck "unready" without a capacity table;
   `ImsSmsDispatcher` gated IMS SMS behind `mIsSmsOverImsOnly`;
   `GsmSMSDispatcher` sent CS SMS through Samsung's `ISehRadioMessaging`;
   `ImsResolver` defaulted to `com.sec.imsservice`, which is absent; and
   qcrild reported PCO data with empty contents that Samsung's
   `ImsIntentReceiver` indexed blindly.
4. **Root cause.** The donor telephony stack is bound at multiple points
   to Samsung radio HAL extensions, while the target serves the standard
   IRadio interfaces (sim, messaging) via qcrild.
5. **What the donor expects.** `ISehRadioSim` / `ISehRadioMessaging` HAL
   instances, Samsung's IMS app, and non-empty PCO contents.
6. **What the target provides.** Standard
   `android.hardware.radio.sim` / `radio.messaging` served by qcrild,
   the Qualcomm IMS service (`org.codeaurora.ims`), and PCO contents that
   can be empty. (Verified from source code.)
7. **Sources inspected.** One UI `telephony-common.jar`: `UiccController`,
   `AdnRecordLoader`, `IccPhoneBookInterfaceManager`, `DataNetwork`,
   `ImsSmsDispatcher`, `GsmSMSDispatcher`, `SignalStrengthController`,
   `ImsResolver`; plus device logs for the symptoms above.
8. **Methods tried.** A coordinated set of client-side redirects: the
   three "default" modem-service switches in `UiccController` were
   re-targeted so the standard AOSP path (RIL to `IRadioSim`) is taken;
   the ADN/FDN phonebook load was routed to the AOSP EF loader with the
   extension-EF offset (+0x10: ADN 6F3A to EXT1 6F4A, FDN 6F3B to EXT2
   6F4B); a USIM capacity table (13 fields: type, max, length, used) is
   synthesized from the AOSP EF_ADN record size; empty PCO updates are
   dropped before broadcast; the SMS-over-IMS-only gate was replaced with
   an IMS-registered gate in two places; CS SMS goes through the AOSP
   `IRadioMessaging` branch; signal bars are published from measured AOSP
   levels when no vendor signal-bar indication arrives; and the IMS
   resolver default was changed to `org.codeaurora.ims`.
9. **Failed methods.** Setting the RIL `initPB` property alone was not
   sufficient for SIM contacts (Documented historical result);
   TROUBLESHOOTING.md records the layering lesson — modem registration,
   RIL phonebook properties and the Samsung Contacts ready flag are
   separate layers.
10. **Current solution.** The full AOSP radio path described above, plus
    the provider-data readiness marker: `sim2_db_ready=1` must be set in
    SettingsProvider global data for the correct (LOADED/READY) slot, and
    Samsung Contacts must be reloaded, for SIM contacts to appear.
    HANDOVER.md confirms the marker does not carry inside the image — it
    is published at runtime.
11. **Files changed.** `system/framework/telephony-common.jar` (eight
    classes); `system/etc/init/xmos_simpb.rc` added (SIM phonebook RIL
    properties).
12. **Scripts/source.** `xmos/patch_telephony.py`; `tools/rom_bake.sh`.
13. **Application method.** Patch telephony-common.jar and bake it; the
    ready marker is published per slot at runtime; only handle slots in
    the LOADED or READY state, and never write the marker for the wrong
    slot.
14. **Test method.** Verify SIM registration and calls; send/receive SMS
    on both paths; query the SIM contact count (report counts and
    capacity, not personal names or numbers, per project rule); confirm
    signal bars against measured levels; reboot and confirm contacts
    persist.
15. **Verification status.** Verified on physical device: SMS verified by
    the user (2026-12-14); the second slot showed 50 SIM records after
    the marker was set and Contacts reloaded, and the records survived a
    reboot (2026-12-15); SIM visible and LTE registration queries
    succeeded; signal bars operate at the AOSP level (lteLevel=4
    verified). Open: IMS registration (VoLTE reports reg=false);
    mobile data was disabled by user setting during the session, so
    roaming/hotspot behavior remains unverified; network extras beyond
    signal bars are absent.
16. **Known side effects.** Samsung radio extras (network features, satellite,
    service menus) are absent by design; IMS/VoLTE does not register;
    empty PCO contents are dropped, which is correct for this qcrild but
    would also drop legitimate empty-content updates elsewhere.
17. **Transferable lesson.** Map every donor radio HAL touchpoint to the
    standard IRadio interface it extends — Samsung's Seh HALs are thin
    extensions of AOSP ones, so the AOSP path usually answers the same
    cache messages. Treat provider-data readiness markers as a separate
    layer above the RIL: the patch makes data available, the marker makes
    the donor app consume it.

### Case (k): DeX touchpad input mapping + virtual sec_touchpad

1. **Problem definition.** Wireless DeX "use the phone as a touchpad"
   requires an input device named `sec_touchpad`; Samsung's InputReader
   hands that device's path to the InputDispatcher, which writes
   touchpad touches as multitouch events to its evdev node. The onyx
   device has no input device with that name.
2. **User-visible symptom.** No cursor or touch input from the
   phone-touchpad mode on the external display when the device is absent;
   the mode worked once the device existed.
3. **Technical error.** Samsung InputReader's Samsung-specific mapping
   never finds `N: Name="sec_touchpad"` in `/proc/bus/input/devices`.
   When the older helper module was removed, the device disappeared from
   that file and the touchpad functions stopped — confirming the mapping
   keys on the device name. (Documented historical result,
   2026-12-15.)
4. **Root cause.** The OEM input pipeline is keyed on a Samsung hardware
   device name, not on generic touchpad capabilities.
5. **What the donor expects.** A touch input device whose name is exactly
   `sec_touchpad` (Samsung hardware naming) with multitouch protocol
   support.
6. **What the target provides.** A `/dev/uinput`-capable kernel and the
   standard multitouch event protocol; the donor InputReader
   (`libinputreader.so`, SHA-256 dc23c26f…) is used unmodified in both
   the device and the stage-reconciled tree.
7. **Sources inspected.** Samsung InputReader behavior, the virtual device
   source `tools/oneui_dex_touchpad/sec_touchpad.c`, the module's
   `service.sh` (hash verification, single-device check), and
   `/proc/bus/input/devices` observations.
8. **Methods tried.** A virtual uinput device named `sec_touchpad`
   (bus BUS_VIRTUAL, vendor 0x04e8, product 0xa000) exposing
   INPUT_PROP_POINTER, MT slots (up to 10), tracking IDs, ABS_X/ABS_Y at
   the phone's 1280x2772 resolution with resolution 12, and finger/tap
   key bits. The KernelSU module `oneui_dex_touchpad` starts it after
   boot completed, first verifying the InputReader and helper hashes and
   refusing to run on hash mismatch; it checks the device is not already
   present and confirms no second device opens at runtime.
9. **Failed methods.** The old `xmos_dex_touchpad` module performed
   SELinux and bind-mount operations and was superseded by the new module
   (which does neither). In the ROM bake, launching the virtual device
   from its own SELinux domain broke the boot (2026-12-15), so the helper
   is deliberately absent from the current ROM image
   (`tools/rom_bake.sh` comment; Documented historical result).
10. **Current solution.** The helper binary plus the
    `oneui_dex_touchpad` module on the device; the ROM image carries the
    (unmodified-donor) InputReader replacement but not the helper. The
    module's `state.log` must show `ready` with a single `sec_touchpad`
    on the next normal boot; that check is pending. SystemUI's
    TouchpadActivity and VirtualTouchpad components are already open on
    this build.
11. **Files changed.** `tools/oneui_dex_touchpad/{sec_touchpad.c,
    service.sh, module.prop}`; no framework or services.jar change
    (InputReader replaced in the image by the donor-matching build, not
    patched).
12. **Scripts/source.** `tools/oneui_dex_touchpad/*`; build step E in
    `docs/BUILD_PIPELINE.md` (NDK clang compile and SHA-256);
    `tools/package_daily_support.py` packaging.
13. **Application method.** Compile the helper with the NDK, ship via the
    daily-support package or the module, start at boot completed with the
    hash checks; rollback is disabling the module in the KernelSU manager
    and rebooting.
14. **Test method.** Enter wireless DeX phone-touchpad mode; on the
    external display verify cursor movement, tap and two-finger scroll;
    confirm exactly one `sec_touchpad` in `/proc/bus/input/devices` and a
    `ready` state.log entry.
15. **Verification status.** Verified on physical device: Android
    recognized MOUSE and TOUCHPAD sources, HOVER_MOVE was seen on the
    external display (displayId 6), and the user confirmed movement,
    click and two-finger scroll. The module's full next-boot check
    (ready state, single device, physical DeX functions together) is Not
    tested yet.
16. **Known side effects.** The virtual device carries Samsung USB IDs;
    its event stream beyond the verified gestures was not characterized.
    The helper is not in the image and depends on the module (or an
    equivalent start mechanism) being present at each boot.
17. **Transferable lesson.** OEM input pipelines key on device names, not
    capabilities. A faithful uinput device using the donor's exact name
    is often sufficient — in this case no framework patch was needed.
    Isolate the helper in a module so a failed SELinux domain experiment
    (as in the ROM bake) can be excluded without losing the working
    device-side setup.

## Status summary

| Case | State |
| --- | --- |
| (a) audio permission controller | Solved and verified |
| (b) A2DP offload codec | Solved and verified; offload path unused |
| (c) music fine volume | Solved and verified |
| (d) receiver-export crash | Solved and verified |
| (e) call routing strategy | Solved and verified; ROM-stage necessity open |
| (f) HWC backlight | Manual path verified; auto brightness open |
| (g) light-event clock | Clock verified; visual auto response untested |
| (h) QESD binding | Open; production integration not done |
| (i) battery SELinux rule | Solved and verified |
| (j) telephony Seh to radio.sim | Solved and verified; IMS open |
| (k) DeX touchpad | Device-verified; image embedding open |
