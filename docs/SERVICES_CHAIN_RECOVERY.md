# Services.jar chain recovery status

This document records the first reverse-engineering pass over the services
patch chain, performed on 2026-12-15 against the preserved artifacts of the
project. It turns the "final services chain" row of
[REPRODUCIBILITY_GAPS.md](REPRODUCIBILITY_GAPS.md) from a vague item into an
auditable punch list. No Samsung smali content is included here; the raw
diffs stay in the local working copy.

## Evidence base

Three JARs were disassembled (baksmali 2.5.2, the container carve from
`xmos/patch_services.py`):

| Artifact | SHA-256 (prefix) | Meaning |
| --- | --- | --- |
| Samsung stock services.jar (SM-S911B EUX S911BXXS9EZCI) | 5022bf17… | the donor input |
| Booted-candidate jar (`stage/services_patched.jar`) | 9d11b601… | the jar verified in the running device image of 2026-12-15 |
| Pinned reconciled jar (`stage-reconciled/services_patched.jar`) | 7aec4192… | the module-free candidate input pinned in `reconcile-2026-12-15` |

A normalized tree diff (round-trip artifacts from the smali/baksmali
assembly cycle removed, the global step-3 `waitForService` redirect
subtracted) reduced 87 differing files to a classified set.

## What is already scripted (published patch sources)

- The 26-step ordered chain in `xmos/patch_services.py` (`main`, steps 1–26)
  plus the `--*-only` single-patch modes.
- `xmos/patch_knox.py` (IcccManagerService getSecureData/getTrustedBootData,
  KnoxGuard state paths) for `services.jar`.
- `xmos/patch_nfc_startup_trial.py` and the NFC persistence helper of
  step 21.
- The active-stream fallback (`--active-stream-only`), present only in the
  reconciled jar.

The normalized diff shows these sources semantically cover the large
majority of the historical changes, including most files that previously
looked "unreproducible". Several historical edits are earlier variants of
the released patch functions and need no new code; the released versions
supersede them.

## Files still needing scripted recovery

These are the remaining classes whose historical change is not produced by
any published patch source (file names only; each diff is preserved
locally for the implementer):

| File (services.jar) | Observed change |
| --- | --- |
| android/os/epic/EpicAIDLObject.smali | equal-size block replaced (likely .line/format artifact — confirm) |
| android/os/epic/EpicHIDLObject.smali | same as above |
| com/android/server/ServiceKeeper.smali | 1 line |
| com/android/server/am/AppErrors.smali | 154 lines replaced |
| com/android/server/Watchdog$$ExternalSyntheticLambda1.smali | 40 lines replaced |
| com/android/server/am/ProcessErrorStateRecord.smali | 26 lines replaced |
| com/android/server/autofill/Helper.smali | 1 line |
| com/android/server/chimera/psitracker/PSITrackerCollector.smali | 1 line |
| com/android/server/am/ActivityManagerService.smali | +2 −1154: a large method body removal beyond steps 8/10 |
| com/android/server/am/BroadcastController.smali | earlier receiver-export variant (superseded by step 23; confirm parity) |
| com/android/server/audio/AudioService$VolumeStreamState.smali | earlier music-volume variant (superseded by step 24; confirm parity) |
| com/android/server/audio/BtHelper.smali | earlier codec variant (superseded by step 25; confirm parity) |
| com/android/server/health/HealthRegCallbackAidl.smali | earlier step-2 variant (confirm parity) |
| com/android/server/ProfileService.smali | earlier step-20 variant (confirm parity) |
| com/android/server/SystemServer.smali | step 4 variant plus extra session edit |
| com/android/server/StorageManagerService.smali | earlier steps 15/16 variants (confirm parity) |
| com/android/server/am/ProcessList.smali | earlier step-19 lmkd variant (confirm parity) |
| com/android/server/wm/RecentTasks.smali | earlier step-18 variant (confirm parity) |
| com/android/server/pm/UserDataPreparer.smali | earlier steps 11/12 variants (confirm parity) |
| com/samsung/android/camera/CameraServiceWorker.smali | earlier step-5 variant plus extra session edit |
| com/android/server/power/PowerManagerService.smali | step 26 plus extra session edit |
| com/samsung/android/knox/custom/KnoxCustomManagerService.smali | 5 lines (knox family; confirm parity) |
| com/samsung/android/server/audio/AudioHqmHelper.smali | 1 line |
| com/samsung/android/server/audio/ScreenSharingHelper.smali | 1 line |
| com/android/server/pm/PmHook.smali | 1 line |
| com/android/server/power/PowerManagerUtil$ScreenOnProfiler.smali | 3 lines |
| com/android/server/power/ShutdownThread.smali | 5 lines |
| com/android/server/sepunion/cover/Feature.smali | 5 lines |

(The reconciled jar adds the same set plus the active-stream fallback,
which is already scripted.)

## Method note for the implementer

1. Recovered artifacts and per-file diffs live in the local working copy;
   they contain Samsung smali and must not be published.
2. For each file above, derive the patch from the recorded diff, express it
   as a new step or a refinement of the existing step in
   `xmos/patch_services.py` (or `xmos/patch_knox.py` for the knox family),
   with the same assertion discipline: refuse an unexpected layout.
3. Verification target: running the full chain on the pinned Samsung stock
   jar must produce a jar whose smali tree matches the booted or reconciled
   artifact semantically (normalized diff empty except for listed
   round-trip artifacts), and preferably byte-identically.
4. Historical variants that the released patchers supersede are listed so
   nobody re-derives them twice.

## Status

- 2026-12-15: evidence extracted and classified; punch list above.
  No new patch functions have been written yet.
