# First boot guide — how One UI first booted on onyx

This document reconstructs, from the project's own records only, how the
One UI 8 port first booted on the POCO F7 Global (onyx). It separates the
**minimum first-boot patch set** (what was mandatory to get a stable boot
at all) from the **later feature fixes** (what made calls, SMS, Bluetooth,
NFC, brightness and so on usable afterwards).

Every claim below is backed by a cited file in the development repo
(`D:\OneUI-InfinityX`). Where the record is silent, this document says
"Not documented" instead of guessing. No Samsung smali content is quoted
here; patches are described at the behavioral level.

## 1. Evidence sources

| Source | What it records |
| --- | --- |
| `docs/CODEX_CONTEXT.md` | Project identity, method, strict device rules |
| `docs/PROJE_DURUMU.md` | Takeover architecture, fixed tools, working/broken lists |
| `docs/ONEUI_TAKEOVER_KAYIT.md` | Verified takeover state snapshot (2026-12-14) |
| `docs/01-boyut.md` | Super partition size budget (2026-12-13) |
| `docs/brief-01..06-*.md` | Build tooling brief series |
| `docs/02-yol-haritasi.md`, `docs/03-flas-plani.md` | Roadmap and flash/rollback plan |
| `docs/ROM-01-plan.md` | Takeover-to-ROM mapping and first flash attempt |
| `docs/DEVIR-codex.md` | Baked-ROM build/flash loop and per-fix updates |
| `docs/rom-crash-test.md`, `docs/hata-triyaj.md`, `docs/knox-error-fix.md` | Crash triage records |
| `docs/backlight-hwc-2026-12-15.md`, `docs/brightness-clock-2026-12-15.md`, `docs/onyx-s23-uyum-2026-12-15.md` | Brightness work |
| `docs/gunluk-kullanim-dogrulama.md`, `docs/rom-gerileme-2026-12-15.md`, `docs/imaj-ciktilari.md` | Daily-use validation, DeX touchpad, image output rules |
| `xmos/patch_services.py` (comments) | Numbered takeover crash-fix chronology |
| `git log` (3 commits, see §10) | Checkpoint dates and content |

## 2. Base and donor

| Item | Value | Source |
| --- | --- | --- |
| Target device | POCO F7 Global (onyx), Snapdragon, virtual A/B, slot `_b` | `docs/03-flas-plani.md` |
| Host ROM | Infinity X 3.12 (AOSP-based custom ROM, Android 16) | `docs/CODEX_CONTEXT.md` |
| Host root | KernelSU-family (ReSukiSU LKM) patched into `init_boot`, KMI android15-6.6 | `docs/DEVIR-codex.md` |
| Bootloader | Unlocked by the owner; never to be re-locked | `docs/CODEX_CONTEXT.md`, `AGENTS.md` |
| Donor firmware | Samsung Galaxy S23 SM-S911B (EUX), One UI 8, build BP2A.250605.031.A3.S911BXXS9EZCI | `docs/PROJE_DURUMU.md` |

Why the S23 (S911B) donor was chosen over other Samsung variants:
**Not documented.** The donor identity itself is pinned as project
identity (`release/OneUI-for-onyx/AGENTS.md`, `docs/firmware-lock.json`).

## 3. What was extracted, modified, kept

### Extracted from the donor

The three donor user partitions were the port target:

| Image | Raw size | Final repacked size (lz4hc) |
| --- | ---: | ---: |
| `system.img` (system-as-root) | 7,304,466,432 B | 5,460,123,648 B |
| `product.img` | 1,406,119,936 B | 910,020,608 B |
| `system_ext.img` | 176,680,960 B | 152,305,664 B |

(`docs/01-boyut.md`, `docs/brief-06-flas-plani.md`.) Extraction used
`fsck.erofs --extract` with xattrs preserved, metadata (fs_config,
file_contexts) regenerated from the real tree, and validated with
`tools/meta_check.py` (`docs/brief-01-tools.md`, `brief-02`,
`brief-03`, `docs/tools.md`). The system image root is an Android root
directory, i.e. system-as-root; the metadata generators had to stop
prefixing system paths with `system/` (`docs/brief-05-system-as-root.md`).

### Kept from the host (Infinity X)

Everything hardware-specific stayed untouched: kernel and boot chain
(`boot`, `init_boot` with KernelSU), recovery, `vendor`, `odm`,
`vendor_dlkm`, `system_dlkm`, modem/RIL (`docs/CODEX_CONTEXT.md`,
`docs/02-yol-haritasi.md`, `docs/ROM-01-plan.md`). Boot-chain and firmware
partitions (xbl, abl, devinfo, persist, modem, frp) are strictly
forbidden (`AGENTS.md`, `docs/DEVIR-codex.md`).

### Modified

- Donor images: debloated and repacked to fit the super group budget
  (`docs/01-boyut.md`, `docs/brief-01-tools.md`).
- Samsung `services.jar` / `framework.jar` / telephony JARs and audio
  client libraries: adapted to the host's HAL and AIDL ABI (the patch
  chain, see §5–§7).
- Host vendor for the baked ROM stage: FBE lines removed from
  `fstab.qcom`, QTI USB gadget HAL disabled
  (`docs/DEVIR-codex.md`, "Derleme ve deneme döngüsü").

### Size budget (why repacking was mandatory)

Super: 11,811,160,064 B; group `qti_dynamic_partitions_b` max
11,806,965,760 B; partitions kept from Infinity X consume
2,944,212,992 B. The raw donor trio (8,887,267,328 B) exceeded the
budget by about 24.5 MB, so extraction + debloat + EROFS lz4hc repack
was required before any boot attempt. The final trio was
6,522,449,920 B — about 2.3 GB of headroom
(`docs/01-boyut.md`, `docs/brief-06-flas-plani.md`).

## 4. How the takeover method emerged

The permanent ROM did not come first. The method that produced the
first successful One UI boots was a **runtime takeover**: One UI staged
over a running Infinity X host, booted from the device's own data
partition inside a mount namespace, using the host's kernel, vendor
HALs and (initially) its audioserver, lmkd, keystore and vold
(`docs/PROJE_DURUMU.md` "Mimari").

Key elements, all recorded before the ROM stage:

- Scripts live on the phone under `/data/local/tmp/xmos/`; One UI
  images under `/data/adb/xmos/img/oneui/`; guest data as plain loop
  images (about 9.9 GB and a 2.2 GB userdata image)
  (`docs/ONEUI_TAKEOVER_KAYIT.md` "Dosyaların yeri").
- `xmos_switch.sh --check` performs pre-checks; `xmos_go.sh oneui`
  switches; `xmos_prepare.sh` prepares the guest root and bind-mounts
  patched files into place; `xmos_inner.sh` starts guest init/zygote
  and applies properties. A plain `reboot` returns to Infinity X; a
  guest crash also fails safe back to the host (`docs/PROJE_DURUMU.md`).
- Root comes from KernelSU; properties are applied with
  `resetprop -n` only, never persisted to disk
  (`docs/ONEUI_TAKEOVER_KAYIT.md` "Kurallar").
- Patched JARs/libraries are produced on the PC by the
  `xmos/patch_*.py` tools and `xmos/remap_aidl.py` (which maps Samsung
  audio AIDL transaction codes to the host's, producing
  `*_hostabi.so` libraries) (`docs/PROJE_DURUMU.md` "Şimdiye kadar
  düzeltilenler").
- **The takeover/staging shell scripts themselves are private and NOT
  in this repository.** Only the PC-side patch tools are tracked. This
  is stated by the takeover record's file table and is a deliberate
  release boundary; do not expect to rebuild the takeover from this
  repo alone.

How exactly the idea to stage One UI from `/data` inside a namespace
first arose (alternative designs considered, etc.): **Not documented.**
The earliest dated takeover evidence is the numbered crash-fix
commentary in `xmos/patch_services.py`, starting 2026-12-12.

Note on the early host: the earliest takeover comments (steps 5, 6, 7
in `xmos/patch_services.py`, dated 2026-12-12) describe the host's
cameraserver, keystore super keys and Weaver slots as "HyperOS", while
step 15's comment (2026-12-13) says "Infinity X host". The comments
therefore suggest the takeover was first exercised against a
HyperOS-family host and that the host later became Infinity X 3.12;
the actual host-swap event itself is **Not documented** outside these
comments.

## 5. First-boot failures: the documented crash families

`xmos/patch_services.py` records each system_server-killing failure
with the takeover attempt number on which it was observed. These are
the ground truth for the first-boot fix chronology (takeovers
`first`..`thirty-seventh`, 2026-12-12/13):

| First seen (takeover, date) | Failure | Mandatory fix (patch_services step) |
| --- | --- | --- |
| 7th, 2026-12-12 | `CameraServiceWorker.onBootPhase` triggered a Samsung-only camera transaction the host cameraserver does not know; `ParcelFormatException` killed system_server | Step 5: run the boot-phase work under try/catch so a failure only logs |
| 9th, 2026-12-12 | `LockSettingsService` super-key init: the guest shares the host keystore2, whose user-0 super keys already exist; keystore2 refuses re-init (`IllegalStateException`) and system_server died | Step 6: keep the request, survive the refusal |
| 11th, 2026-12-12 | Weaver: the guest, which has no screen lock, enrolled its unsecured user into a Weaver slot owned by the host's lock secrets | Step 7 (user-requested 2026-12-12): report no Weaver service so lock settings use the no-Weaver path and never write the chip |
| 21st, 2026-12-12 | lmkd watchdog: on an ANR, Samsung's dump writer asked the host lmkd for data it never answers, holding the AMS lock; the watchdog killed system_server after 68 s | Step 8: skip the lmkd part of AMS dumps (diagnostics only are lost) |
| 13th–20th, 2026-12-12 | UsbGadget: at boot completed the guest re-applied USB functions through the host's gadget HAL, USB re-enumerated under adb, IPA channels failed to stop, phone froze | Step 9: answer for the HAL without resetting the gadget; host init keeps owning USB |
| 22nd, 2026-12-12 | Follow-on: stopping the HAL instead left UsbService waiting at boot completed; watchdog killed system_server | Same step 9 design as above |
| 27th, 2026-12-12 | boot_completed properties: the guest re-set `sys.boot_completed`/`dev.bootcomplete`, the host's properties, re-triggering host init actions each time; phone froze | Step 10: the guest writes its own property names instead |
| 32nd, 2026-12-12 | vold/PDP: prepareUserStorage failed; PackageManager destroyed user 0; Samsung's vold triggered a kernel panic through sysrq rather than wipe CE storage (the "freezes" of earlier takeovers) | Step 11: never destroy user data in the guest |
| 33rd, 2026-12-12 | Recovery wipe: with step 11 the guest then called recovery prompt-and-wipe (a factory reset of the whole phone; it failed, system_server died) | Step 12: the wipe call is a no-op; failure is logged and boot continues |
| 11th and 36th, 2026-12-12 | Synthetic-password protector keys stored with rollback resistance accumulated in KeyMint's limited storage across sessions; later keys came back "permanently invalidated" and system_server died | Step 13: store the protector key without rollback resistance |
| 37th, 2026-12-12 | On the first ANR, `Debug.saveDump`/`saveResetReason` attempted `ctl.start` of guest-forbidden init services; the `RuntimeException` killed system_server | Step 14: drop the Samsung dump/reset-reason calls |
| Infinity X host, 2026-12-13 | CE storage: the guest's `/data` is a plain loop image, its vold has no fscrypt policy or CE key; vold refused ("Generating storage key not allowed") and system_server died | Steps 15 and 16: `setCeStorageProtection` succeeds without vold; `unlockCeStorage` marks CE unlocked without calling vold |
| 2026-12-13 | Audio permission path: Samsung's `getPermissionController` transaction code (0x68) differs from the host's (0x71); the guest never pushed app uid/permission state and every AudioRecord was refused `EX_SECURITY`; the Samsung Camera app died at launch | Step 17: call with the host's code via a helper |

Supporting (non-crash but boot-critical) tools recorded in
`docs/PROJE_DURUMU.md`: `patch_framework.py` (camera + the
UidPackageState parcel layout), `remap_aidl.py` (audio policy/flinger
AIDL transaction codes → `*_hostabi.so`), `patch_edm.py` (an MDM wait
of 5 s made camera switching slow; cut to 0.3 s; note: making
`getService()` return null breaks boot), host task profiles
(`guest_task_profiles.json`), `xmos_inner.sh` props (e.g.
`is_expressive_design_enabled=false`), and `knox_disable.txt`
(disabling 11 Knox management packages; kgclient/klmsagent stay as
"required").

## 6. The minimum first-boot patch set

Strictly separated from later feature work: this is what the record
shows was **mandatory** for One UI to reach a stable boot on the host
at all.

| Layer | Mandatory content | Source |
| --- | --- | --- |
| `services.jar` | patch_services.py steps 1–16 (health HAL bridge + registration guard, waitForService redirect, SemDisplayQuality skip, and the crash families of §5: camera worker, lock settings super keys, Weaver, lmkd dump, UsbGadget, boot_completed props, user-data destroy/wipe, SP key, Debug dumps, CE storage) | `xmos/patch_services.py` comments 1–16 |
| `framework.jar` | Camera adaptation + UidPackageState parcel layout to host order | `docs/PROJE_DURUMU.md` tool table |
| Audio client ABI | AIDL transaction remaps producing `*_hostabi.so` (needed for audio to work at all; call-audio routing refinements came later) | `docs/PROJE_DURUMU.md` |
| `libedmnativehelper.so` | Remove the 5 s MDM wait (boot-critical camera path) | `docs/PROJE_DURUMU.md` |
| Task profiles | Host-compatible `task_profiles.json` (guest profiles were otherwise unenforceable) | `docs/hata-triyaj.md` row 6, `docs/PROJE_DURUMU.md` |
| Properties | `is_expressive_design_enabled=false` etc. via `xmos_inner.sh` | `docs/PROJE_DURUMU.md` |
| Knox packages | `knox_disable.txt`: disable 11 Knox management packages (kgclient/klmsagent cannot be disabled) | `docs/PROJE_DURUMU.md` |

Patch steps 17 onward (audio permission codes, recents policy check,
AOSP lmkd protocol, Spqr retry delay, NFC persistence, call strategy,
receiver export flags, music volume, BT codec, dt2w wake) are **later
feature fixes**, not first-boot prerequisites — see §8.

## 7. First successful boot — what worked, what did not

An exact timestamp for the very first successful takeover boot:
**Not documented.** The patch comments imply system_server stopped
dying once the §5 families were fixed across 2026-12-12/13; the first
verified stable snapshot is the takeover record of 2026-12-14
(ready in about 23 s; `docs/ONEUI_TAKEOVER_KAYIT.md`).

Working at the takeover stage (user-verified where stated):

| Feature | Status | Source |
| --- | --- | --- |
| Boot into One UI, return to host via plain reboot | Working; ready ≈ 23 s | `docs/ONEUI_TAKEOVER_KAYIT.md` |
| Outgoing call, two-way audio, speaker/handset switch, call volume | Working (patch 22 + hostabi remap); user verified | `docs/ONEUI_TAKEOVER_KAYIT.md`, `docs/PROJE_DURUMU.md` |
| SMS sending (CS SMS via AOSP IRadioMessaging), mobile data | Working; user verified | `docs/ONEUI_TAKEOVER_KAYIT.md`, `docs/PROJE_DURUMU.md` |
| Signal bars | Correct (SignalStrengthController fallback) | `docs/ONEUI_TAKEOVER_KAYIT.md` |
| Media audio and volume | Working (libaudiohal@aidl adaptation, flag masks) | `docs/ONEUI_TAKEOVER_KAYIT.md` |
| Recents "clear all" | No longer crashes (patch 18) | `docs/ONEUI_TAKEOVER_KAYIT.md` |
| Hardware probe | 8/9 PASS (camera FAIL is a known false negative) | `docs/PROJE_DURUMU.md`, `docs/xmos-hwtest.md` |
| Battery, vibration, sensors, GPS, phone basics, fingerprint service | Listed as working | `docs/PROJE_DURUMU.md` |

Not working / not tested at the takeover stage:

| Item | Status | Source |
| --- | --- | --- |
| VoLTE / IMS | Not registering (reg=false); ImsResolver fell back to the absent Samsung IMS package | `docs/ONEUI_TAKEOVER_KAYIT.md`, `docs/DEVIR-codex.md` (22:40) |
| Incoming call / incoming SMS / Bluetooth pairing / GPS / fingerprint unlock | Tested? Not at record time ("Testi edilmeyen" list) | `docs/ONEUI_TAKEOVER_KAYIT.md` |
| Samsung Camera app | Broken (S23 sensor sizes, cameraId mismatch); replaced by Open Camera | `docs/PROJE_DURUMU.md`, `docs/DEVIR-codex.md` (01:52) |
| MiuiCamera | Removed (missing `miui.*` classes) | `docs/PROJE_DURUMU.md` |
| NFC | Deferred to ROM stage (ANR loop against missing INfc HAL) | `docs/PROJE_DURUMU.md` "Ertelenenler" |
| `/data/media` (shared storage) | Kept read-only by user decision until the ROM stage | `docs/PROJE_DURUMU.md` |
| Knox integrity / Samsung Pay / attestation | Explicitly out of scope, never to be spoofed | `docs/CODEX_CONTEXT.md`, `docs/samsung_katmanlari.md` |
| Host HALs Samsung expects but never get (IQesdSys, CitSensorService, ISehBluetooth, INfc) | Persistent "Waited one second for" log spam; no proven user-visible failure | `docs/PROJE_DURUMU.md`, `docs/hata-triyaj.md` |

## 8. Later feature fixes (after the first stable boot)

These came after boot was stable and are **not** part of the minimum
first-boot set. In patch_services step order: 17 audio permission
codes (mic), 18 recents Knox policy guard, 19 AOSP lmkd protocol,
20 Spqr retry slowdown, 21 NFC persistence suppression, 22 call audio
communication-strategy fallback, 23 receiver export flags (Bluetooth
`HeadsetService` SecurityException; pre-U behavior for system uids),
24 STREAM_MUSIC volume via `setStreamVolumeIndex`, 25 Bluetooth A2DP
real codec instead of Samsung's offload format, 26 double-tap-to-wake
wake-lock edge-lighting skip. NFC itself was enabled by an RRO
(`enable_oem_extension=false`, `tools/xmos_nfc_rro`) plus a
`services-nfc.jar` staged through a KernelSU module
(`docs/DEVIR-codex.md` 22:55–01:52, 2026-12-14/15).

## 9. From runtime takeover to the permanent ROM

The takeover proved feasibility; the ROM stage bakes the same patches
into images so no host system is needed underneath. The mapping and
rules are recorded in `docs/ROM-01-plan.md`:

- Carried as-is: patched JARs, patched native binaries
  (surfaceflinger, vibratorservice, EDM helper), audio compatibility
  libraries, task profiles, floating-feature/camera-feature file
  swaps, properties into `build.prop`, Qualcomm IMS from the host plus
  a Samsung IMS-client hiding, missing host APEXes copied into
  `system/apex`.
- Dropped (takeover-only): hostabi remaps (the ROM's audioserver is
  One UI's own), lock/locksettings cleanups, `/data` bridges,
  linkerconfig, read-only `/data/media` (the ROM formats data).
- Build infrastructure: `tools/rom_bake.sh` applies the stage
  changes; sepolicy class conflicts between Samsung platform policy
  and onyx vendor policy were found and fixed
  (`tools/patch_sepolicy_classes.py`); VINTF matrices were checked and
  no mandatory HAL was missing; seven partition images were backed up
  with SHA-256 before any flash (2026-12-14).
- First permanent flash (night of 2026-12-14): only
  system_b/product_b/system_ext_b were written; One UI reset very
  early in boot (Samsung init: logo → white screen → reset); a control
  experiment restoring the Infinity X images booted fine, isolating
  the failure to the One UI image set (`docs/ROM-01-plan.md` §4).
- The subsequent build/flash loop (`tools/dene.sh` with staged boot
  markers in the Samsung `init.rc` writes, fastbootd flashes, retry)
  plus the dev-module fixes recorded in `docs/DEVIR-codex.md` produced
  the working baked ROM documented in the 2026-12-14/15 updates.
  ext4 was tried and rejected: it does not fit in super (about
  10.8 GB > 8.86 GB), so the images stay EROFS
  (`docs/DEVIR-codex.md`).
- Image build outputs follow the timestamped-folder rules of
  `docs/imaj-ciktilari.md` (fresh `YYYY-MM-DD_HH-MM_SS_<name>`
  directory, `.incomplete` marker until verified, `SHA256SUMS`
  produced per build; implemented by `tools/image_output.sh`).

## 10. Git history (as recorded)

The repository contains **3 commits** (verified via `git log`), not 5:

| Hash | Date (local) | Message |
| --- | --- | --- |
| `d4f49cd` | 2026-12-13 16:14 | init |
| `1bd36d2` | 2026-12-14 01:49 | One UI on Infinity X takeover: working snapshot (2026-12-14) |
| `5d986da` | 2026-12-14 22:43 | One UI on Infinity X: call audio, speaker routing, SMS/IMS fixes |

## 11. What a newcomer should do today

1. Read `docs/OVERVIEW.md`, then `docs/AI_HANDOVER.md` and
   `docs/INPUTS.md` / `docs/REPRODUCIBILITY_GAPS.md` (required by
   `AGENTS.md`).
2. Pin the donor identities exactly as `docs/firmware-lock.json`
   requires; never substitute a "latest" build.
3. Follow `docs/REBUILD_ROADMAP.md` and `docs/BUILD_PIPELINE.md` for
   the extraction → bake → verify pipeline; every output set goes to a
   fresh timestamped directory with `SHA256SUMS` (`docs/imaj-ciktilari.md`).
4. Understand that the minimum first-boot patch set is the
   patch_services steps 1–16 plus the framework/EDM/task-profile/
   property work of §6; steps 17–26 and the module/RRO work are
   feature fixes layered on top.
5. Respect the standing rules: never lock the bootloader, never touch
   boot-chain/firmware partitions, no writes to `/data/media`, no
   commits without owner approval, SELinux stays enforcing
   (`AGENTS.md`, `docs/CODEX_CONTEXT.md`, `docs/02-yol-haritasi.md` §4).
6. Do not attempt the takeover path from this repository: its staging
   scripts are private (§4). The supported path is the baked ROM.

## 12. Explicitly not documented

- Why the S23 (SM-S911B) donor was chosen.
- The exact moment/timestamp of the first successful takeover boot.
- The design discussions that produced the takeover method, and the
  host transition (HyperOS-family → Infinity X) beyond the patch
  comments cited in §4.
- Takeover attempts 1–6 individually (the numbered comments begin at
  the 7th takeover; earlier attempts are only implied by the
  numbering).
- The takeover/staging shell scripts' content (private, not in this
  repository).
