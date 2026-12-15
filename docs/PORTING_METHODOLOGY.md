# Generalized OEM porting methodology

A generalized, OEM-agnostic description of how an OEM userland (in this
project: Samsung One UI 8) is ported onto an existing custom Android base
(in this project: Infinity X 3.12 on the POCO F7 Global, onyx).

## Scope and disclaimer

This document generalizes from exactly one completed port. Every claim is
separated into **what was actually done here** (with a cited evidence file)
and **what is theoretically applicable elsewhere**. Nothing in this
document guarantees that the same method will work for another OEM, another
device, or another donor build. Treat every generalization as a hypothesis
that must be re-validated before use.

Key limitation stated up front: **sharing a SoC between donor and target
alone does not guarantee donor compatibility.** Framework expectations,
feature declarations, service call sites and build-specific code layouts
differ between devices on identical silicon — and the reverse also holds:
this project's donor and target are different device platforms, and the
port works because it translates at the userland boundary, not because the
silicon matches. Both directions are supported by the evidence below: the
published patchers assert on build-specific layouts and refuse unknown
input (Verified from source code: `patch_services.py` header, BUILD_PIPELINE.md
§D), so any donor substitution — same-SoC or not — requires re-validation.

## How to read this document: evidence tags

| Tag | Meaning |
| --- | --- |
| Verified on physical device | Observed on the project phone and recorded in a cited document. |
| Verified from source code | Confirmed by reading a script, manifest or doc in this repository. |
| Documented historical result | A recorded earlier result; not re-verified while writing this page. |
| Documented methodology | A written test plan or acceptance criterion; not a proven result. |
| Theoretical | Generalization beyond this project. Not demonstrated here. |
| Not tested | Open item; no result exists. |

## Stage overview

```mermaid
flowchart TD
    S1["1. Target device selection"] --> S2["2. Donor firmware selection"]
    S2 --> S3["3. Firmware extraction"]
    S3 --> S4["4. Donor/target comparison"]
    S4 --> S5["5. First-boot preparation"]
    S5 --> S6["6. Boot failure diagnosis"]
    S6 --> S7["7. Hardware adaptation"]
    S7 --> S8["8. OEM feature adaptation"]
    S8 --> S9["9. Making it permanent"]
    S9 --> S10["10. Stabilization and security"]
    S6 -. "fails: back to prep" .-> S5
    S7 -. "new failure" .-> S6
    S8 -. "new failure" .-> S6
    S10 -. "regression" .-> S9
```

The loop between stages 5 and 8 is normal. Each adaptation is driven by a
recorded failure, not by guesswork (Verified from source code: OVERVIEW.md).

---

## Stage 1 — Target device selection

### (a) What was done in this project

* Target: POCO F7 Global (onyx) with an unlocked bootloader; working base:
  Infinity X 3.12 (Android 16) already installed and booting; KernelSU
  patched into `init_boot` for backups and runtime trials
  (Verified from source code: OVERVIEW.md requirement table; FLASHING.md
  prerequisites).
* The device was measured before any work: virtual A/B, active slot `_b`,
  `super` 11 811 160 064 B with group `qti_dynamic_partitions_b` capped at
  11 806 965 760 B (Verified on physical device: FLASHING.md "device
  measurements from 2026-12-13"; docs/01-boyut.md).
* Hard rules were fixed before touching anything: the bootloader is never
  relocked, and boot-chain / firmware partitions (`xbl`, `abl`, `devinfo`,
  `persist`, `modem`, `frp`) are never written (Verified from source code:
  repo AGENTS.md).

### (b) Theoretical

Selection criteria worth writing down for any target: an unlockable
bootloader with an official unlock path; an actively maintained custom ROM
for the device (so the host kernel, vendor and boot chain are proven);
Treble-compliant dynamic partitions; a documented slot / recovery story;
and community knowledge of its partition layout. The safest pattern — and
the one this project uses — is to graft donor userland onto a base that
already boots, instead of trying to boot a donor kernel. A constraint list
("never relock; never touch the boot chain") should be a written project
rule from day one, not an afterthought.

---

## Stage 2 — Donor firmware selection

### (a) What was done in this project

* Donor pinned: Samsung Galaxy S23 SM-S911B, EUX, S911BXXS9EZCI
  (One UI 8). Host pinned: Infinity X 3.12 onyx full OTA (22.08.2026
  GAPPS build). Both are pinned by name and SHA-256 in
  `release/OneUI-for-onyx/firmware-lock.json` and verified by
  `tools/preflight.py`; substituting a "latest" build is explicitly
  forbidden (Verified from source code: OVERVIEW.md; REBUILD_ROADMAP.md;
  INPUTS.md).
* The patchers were written for these specific builds and binary layouts.
  A model/build or reference-hash mismatch means the attempt is recorded
  as a porting task instead of being forced through
  (Verified from source code: BUILD_PIPELINE.md §A and §D).
* Only the donor's `system`, `system_ext` and `product` outputs are
  targeted; nothing else in the donor is used (Verified from source code:
  BUILD_PIPELINE.md §A).

### (b) Theoretical

Donor criteria that held here and are plausible elsewhere: the donor's
Android major version should match the host base's Android major version
(both are Android 16 here); a full OTA or AP package must be publicly
obtainable and hash-pinnable; a region variant should be chosen that
matches the target's regional feature set (EUX for a Global device here);
and the donor's known failure modes should already be documented by a
community. Pin identities by hash, never by version string. And repeat the
key limitation: a same-SoC donor is neither required (not the case here)
nor sufficient (patch-level layouts differ per build) for compatibility.

---

## Stage 3 — Firmware extraction

### (a) What was done in this project — formats actually used

| Container / format | Used here | Evidence |
| --- | --- | --- |
| OTA `payload.bin` (full OTA), ops REPLACE, REPLACE_BZ, REPLACE_XZ, ZERO | Yes — host (Infinity X) images: system, system_ext, vendor, product | Verified from source code: BUILD_PIPELINE.md §B (`tools/payload_extract.py`) |
| Samsung firmware ZIP → AP `*.tar.md5` | Yes — donor archive entry point | Verified from source code: BUILD_PIPELINE.md §A (`xmos/oneui_extract.py`) |
| `super.img.lz4` (LZ4-compressed Samsung super image) | Yes — supported donor input | Verified from source code: BUILD_PIPELINE.md §A |
| Sparse or raw `super.img` | Yes — supported donor inputs | Verified from source code: BUILD_PIPELINE.md §A |
| EROFS read-only filesystem with xattr metadata | Yes — all three donor images are EROFS (7 304 466 432 / 1 406 119 936 / 176 680 960 B) | Verified from source code: docs/01-boyut.md; unpack path BUILD_PIPELINE.md §C (`tools/unpack.sh`, `tools/meta_check.py`) |
| ext4 / ext-family images | Partially — some Infinity X system/system_ext copies are not EROFS; read-only extraction (e.g. `debugfs`) was done by hand; the ext metadata path is not automated | Verified from source code: BUILD_PIPELINE.md §B; docs/onyx-s23-uyum-2026-12-15.md |

Formats explicitly **not used** in this project (do not assume they are
supported): applying an incremental OTA's full operation set beyond the
four listed ops; extracting donor `boot`, `modem`, `recovery`, CSC/OMC or
PIT content; MTK scatter/payload packaging; Samsung `.bin` boot images;
rebuilding AVB-signed images. (Verified from source code: BUILD_PIPELINE.md
§A–§B scope statements.)

Two extraction lessons worth carrying to any port:

1. Metadata is part of the payload. `fs_config`, `file_contexts`, uid/gid,
   modes, symlinks, `security.selinux` and `security.capability` must be
   preserved and re-checked after unpacking; matching file names alone is
   not sufficient (Verified from source code: BUILD_PIPELINE.md §C,
   `tools/meta_check.py`).
2. Do not trust a help string. An on-device `fsck.erofs` lists an
   `--xattrs` option yet still returned `EOPNOTSUPP` at the `setxattr`
   stage in this project. Verify label and capability preservation on a
   small sample before trusting any path (Verified on physical device:
   BUILD_PIPELINE.md §C).

### (b) Theoretical

Other ecosystems use other packaging (Fastboot images, incremental OTAs
with more op types, sparse conversions, vendor-specific archives). The
general rules hold regardless of format: pin the archive hash first,
extract read-only into fresh project paths, detect the filesystem by
signature rather than by file name, and verify metadata — not just
content — before anything downstream runs.

---

## Stage 4 — Donor/target comparison

### (a) What was done in this project

* Size budget. Donor total 8 887 267 328 B against a dynamic-partition
  group budget of 8 862 752 768 B → at least 24 514 560 B had to be won
  back by debloating or stronger compression, because EROFS is read-only
  and must be unpacked and repacked anyway for patching
  (Verified from source code: docs/01-boyut.md; docs/02-yol-haritasi.md §1.2).
* Hardware-interface gap inventory. The host vendor exposes **no**
  `vendor.samsung.*` HALs at all, while the guest's framework-level
  `samsung.android.*` services do register inside `system_server`. The gap
  is therefore below the framework, at the vendor HAL boundary, and was
  tabulated per HAL group with a status per group
  (Documented historical result: docs/samsung_katmanlari.md, based on the
  recorded `logs/live/samsung_*.txt` inventories).
* Resource ownership conflicts. The effective `power_profile.xml` source
  was identified on the device with `cmd overlay lookup --verbose`
  (a Samsung auto-generated product RRO), showing that the donor's product
  overlay wins over the host's 6500 mAh profile
  (Verified on physical device: docs/onyx-s23-uyum-2026-12-15.md).
* Provenance checks by hash. A suspected-patched display library and the
  vendor `build.prop` were SHA-256-matched between the live device and the
  original `vendor.img`, ruling out the tampering hypothesis; and a
  negative finding was recorded that the original host system
  `build.prop` does not contain the `hwc_set_backlight` property
  (Verified on physical device: docs/onyx-s23-uyum-2026-12-15.md).

### (b) Theoretical

Comparison checklist, ordered by how early each item bites:

| Comparison | Question it answers |
| --- | --- |
| Dynamic-partition size budget | Can the donor userland fit at all? |
| VINTF: framework compatibility matrix vs device manifest (both directions) | Are mandatory HAL interfaces declared? |
| OEM-only HAL/service inventory | Which vendor interfaces does the donor UI assume? |
| `build.prop` / `ro.product.*` diff per partition | Which components will pick a wrong hardware profile? |
| SELinux policy diff | What will be denied at first boot? |
| Permission / privapp XML diff | Which grants are missing or extra? |
| Overlay conflict map (`cmd overlay lookup`) | Which resource wins per conflict? |
| Filesystem format + metadata | Will the images mount with correct labels/caps? |

---

## Stage 5 — First-boot preparation

### (a) What was done in this project

Keep vs replace decisions (Verified from source code: OVERVIEW.md,
REBUILD_ROADMAP.md):

| Component | Decision | Why |
| --- | --- | --- |
| Kernel, `boot`, `init_boot` (KernelSU), `recovery` | Keep host | Boot chain must not be modified |
| `vendor`, `odm`, `vendor_dlkm`, `system_dlkm` | Keep host | Everything hardware-specific |
| Modem / RIL firmware | Keep host | Same reason |
| `system`, `system_ext`, `product` | Replace with adapted donor userland | This is the port |
| `/data` | Freshly formatted at install | Clean first boot |
| A small set of matching client libraries and properties | Add at the boundary | e.g. audio HAL client libs, `radio.sim` path, input name map, HWC backlight property (OVERVIEW.md) |

Preparation rules that were actually applied:

* Original extracted images are archived unmodified with recorded
  SHA-256 hashes; patchers never overwrite their input
  (Verified from source code: BUILD_PIPELINE.md §A, §D).
* Debloat is done in small groups, dependencies checked per path across
  all three trees, and the **compressed** output size is measured, not
  the raw size of removed files; an alternative compression choice
  requires verifying the kernel's EROFS support
  (Documented methodology: docs/02-yol-haritasi.md §1.2).
* First-boot acceptance was defined in advance: `sys.boot_completed=1`,
  the UI responds to input, and 10 minutes without a reboot or a
  repeating SystemUI crash. Optional modules stay disabled on the first
  trial, and each trial changes exactly one variable
  (Documented methodology: docs/02-yol-haritasi.md §1.3).

### (b) Theoretical

The general principle: keep everything hardware-specific, replace only the
UI/userland partitions, and prepare a *minimal* first boot — optional
components disabled — so that the first stable baseline is reachable
before any OEM feature is added. A first boot that only reaches the setup
wizard or home screen is a success criterion on its own; feature work
starts after it.

---

## Stage 6 — Boot failure diagnosis by boot stage

### (a) What was done in this project

Log-collection procedure actually written down (Documented methodology:
docs/02-yol-haritasi.md §3):

* Start a live log at the moment the device appears: `adb devices`,
  `adb logcat -b all -v threadtime`; read `crash` buffer, `getprop`
  (`ro.boot.slot_suffix`, `sys.boot_completed`, `ro.vendor.api_level`),
  `getenforce`; pstore read-only via root; if ADB never appears, that
  itself is recorded.
* Order events chronologically: first mount / VINTF error, then `init`,
  `zygote`, `system_server`, SystemUI. Later repeats of an error must not
  be confused with the first cause.
* Crash-buffer line count is not the crash count — evaluate with process
  name, time and user impact (Documented historical result:
  TEST_MATRIX.md).

Real failure classes recorded in this project's services patcher
(Verified from source code: `xmos/patch_services.py` header; described
here only at class level):

* An OEM-only health HAL extension: null dereference on registration,
  leaving battery info empty — which reads as 0% battery and can trigger
  a low-battery shutdown.
* Unbounded `waitForService` on HAL instance names the host VINTF does
  not declare — `system_server` hangs forever; patched to fall back to a
  non-blocking lookup.
* A blocking OEM display-quality service, camera-worker boot-phase
  failures, an absent hardware-keystore Weaver path, a refused keystore
  super-key init that would otherwise kill `system_server`.
* A missing OEM device-policy service crashing the Recents "Close all"
  path; OEM-only lmkd commands that the host kernel/lmkd does not
  implement; a missing OEM binder service needing a retry loop; a shared
  NFC process assumed persistent.
* A helper-daemon restart loop observed live: three Samsung auxiliary
  daemons restarting roughly every five seconds (26 starts in one
  20 000-line window) because device nodes and USB selection files the
  donor expects do not exist on the host — each with its own recorded
  exit code (Verified on physical device:
  docs/onyx-s23-uyum-2026-12-15.md).

### (b) Theoretical

Stage → likely donor-side cause mapping, generalized:

| Boot stage | Typical symptom | Likely donor-side cause |
| --- | --- | --- |
| Bootloader / early kernel | No adb at all; device dead or rebooting blindly | Wrong boot image — out of scope by design here (boot chain kept), tag: Not tested |
| Kernel / first mount / VINTF | Early reboot, mount aborts | Wrong filesystem format, lost xattr metadata, undeclared mandatory interfaces |
| `init` services | Services missing / failing before zygote | Unknown init properties, wrong paths, denied actions |
| `system_server` | Boot loop with adb up; crash buffer full | Unmet HAL waits, null-registered OEM binder services, unsupported OEM commands |
| SystemUI / launcher | UI crash loop after boot completes | Missing OEM services backing UI features, missing permissions |

Two method rules generalize directly: change one variable per trial, and
preserve enforcing SELinux while diagnosing — fix mislabeled files before
considering any policy change (Documented methodology:
docs/02-yol-haritasi.md §2).

---

## Stage 7 — Hardware adaptation

### (a) What was done in this project

Per-area results, all from project records (status symbols follow
docs/samsung_katmanlari.md):

| Area | Method used | Status / evidence |
| --- | --- | --- |
| Audio | Host audioserver with a host-ABI remap for Samsung audio clients; dedicated call-audio patcher and an `ixaudio` input group | Call audio two-way passed on three paths (Documented historical result: TEST_MATRIX.md; docs/samsung_katmanlari.md) |
| Radio / SIM / SMS | AOSP radio path substitution in the donor telephony code | SIM and SMS working, user-confirmed for SMS; signal bars on the AOSP level (Documented historical result) |
| IMS / VoLTE | Not solved | IMS registration does not happen (`reg=false`) — open gap (Documented historical result) |
| Display / backlight | Host property gate (`ro.vendor.display.hwc_set_backlight`) verified statically in the host composer library; power-profile RRO rebuilt from the Global overlay | RRO verified active on device (6500 mAh, 2+3+2+1); standard backlight node physically confirmed — kernel logged the panel command and the user saw the change (Verified on physical device: docs/onyx-s23-uyum-2026-12-15.md) |
| Auto brightness | Deferred | Threshold sets differ between donor (24 points) and target (128 points); calibration is separate work (Not tested) |
| Input | InputReader device-name mapping patch; DeX virtual touchpad helper built from C sources with the NDK | DeX motion/tap/scroll passed (Documented historical result: TEST_MATRIX.md) |
| Battery / health | Donor reads the AOSP health path via a bridge instead of the OEM health HAL | Xiaomi health values readable (Documented historical result) |
| Charging | Dedicated probe script; driver-reported numbers treated as claims, not proof | PD_PPS transition observed; real draw measurement pending (Documented methodology) |
| Camera | Deferred to a later ROM stage | Donor camera app does not open; AOSP camera HAL exists (Not tested) |
| Biometrics | Not tested | May work via the AOSP fingerprint HAL (Not tested) |
| NFC | Deferred | Service up; the donor settings screen crashes with a reproducible `NfcAdapter` null error (Documented historical result) |

The rule behind the table: every adaptation is driven by a recorded
failure, not by guesswork (Verified from source code: OVERVIEW.md).

### (b) Theoretical

Adaptation decision order, generalized:

1. Does a standard AOSP interface exist for the request? → remap the
   client to it (what the audio, telephony and health work did).
2. Does the host vendor provide an equivalent interface? → map to it
   (the HWC backlight property).
3. Neither? → degrade gracefully (fail without killing the process) and
   record the feature as unsupported.

Hardware areas that nearly always need this treatment: audio routing,
RIL, display/composer, sensors, biometrics, thermal, charging, haptics.

---

## Stage 8 — OEM feature adaptation

### (a) What was done in this project

* The donor's framework-level OEM services run inside the guest
  `system_server` and register fine; what breaks is the vendor HAL layer
  beneath them. Each OEM hardware request must therefore be either routed
  to a Qualcomm/AOSP equivalent or explicitly accepted as absent
  (Documented historical result: docs/samsung_katmanlari.md).
* The core adaptation is a 26-step, order-dependent `services.jar` patch
  chain plus companion patchers (framework, telephony, EDM, vibrator
  service, call audio, NFC startup, brightness, SystemUI flashlight
  mapping). Assertions failing on incompatible input is *supported*
  behavior; removing an assertion is not a porting method
  (Verified from source code: `xmos/patch_services.py`; BUILD_PIPELINE.md §D).
* Security-dependent OEM features were deliberately declared out of
  scope: no Knox or attestation spoofing. Samsung Pay/Wallet and Secure
  Folder therefore do not work, and the device's existing key and
  identity services are preserved untouched (Documented historical
  result: docs/samsung_katmanlari.md; repo AGENTS.md).
* Unsupported donor Settings entries are hidden rather than left
  crashing, and the unsupported-feature list is published to the user
  (IMS/VoLTE, donor camera app, NFC settings screen as of the recorded
  state) (Documented historical result: TEST_MATRIX.md;
  REBUILD_ROADMAP.md).

### (b) Theoretical

Generalized triage classes for any OEM feature:

| Class | Action | Example from this project |
| --- | --- | --- |
| Routable | Client-side remap to an AOSP/standard interface | SMS dispatch, health info |
| Degradable | Patch to fail gracefully without killing the host process | Unmet HAL waits, missing policy service |
| Hideable | Remove or hide the donor UI entry | Unsupported Settings entries |
| Refusable | Declare out of scope, keep host security intact | Knox/attestation-dependent features |

A portable methodology should also produce an "unsupported features"
document as a deliverable, not just a working build.

---

## Stage 9 — Making it permanent

The permanence ladder (each step replaces the previous one once proven):

```mermaid
flowchart LR
    T["Runtime trial<br/>(KernelSU support module)"] --> P["Offline patching<br/>(assertions on)"]
    P --> Bk["Bake & repack<br/>(EROFS, metadata preserved)"]
    Bk --> M["Metadata & integrity validation"]
    M --> R["Rollback tested"]
    R --> PERM["Baked into images<br/>(module retired)"]
```

### (a) What was done in this project

1. **Runtime trials via KernelSU modules.** A support module carries
   selected runtime fixes as a read-only additional layer (39 existing
   files preserved) and was verified active on the device; rollback is
   disabling the module in KernelSU and rebooting — the system image is
   unchanged. Module scripts hash-gate their inputs and refuse unknown
   builds. Modules are separate trials and are not all enabled together
   (Verified on physical device: docs/onyx-s23-uyum-2026-12-15.md;
   Verified from source code: repo AGENTS.md, BUILD_PIPELINE.md §E).
2. **Offline patching.** Patchers run with hard assertions on the input's
   class/method layout; separate working and output paths; hashes recorded
   before and after; ELF patches preserve ARM64 BTI entries
   (Verified from source code: BUILD_PIPELINE.md §D).
3. **Bake/repack.** Images are generated offline with erofs-utils
   (`mkfs.erofs -z lz4hc`) using the `file_contexts` and `fs_config`
   metadata produced at unpack time, so SELinux labels and capabilities
   are preserved (Verified from source code: REBUILD_ROADMAP.md;
   `tools/rom_bake.sh`, `tools/repack_all.sh`).
4. **Metadata validation.** `tools/meta_check.py` re-verifies uid/gid,
   modes, symlinks, SELinux labels and capabilities against the source
   trees; each image is additionally checked with `fsck.erofs`
   (Verified from source code: BUILD_PIPELINE.md §C, §I).
5. **Packaging hygiene.** Every output set goes into a fresh
   `YYYY-MM-DD_HH-MM_SS_name` directory, never overwriting earlier ones; a
   `.incomplete` marker stays on until the set is complete and verified;
   `SHA256SUMS` is produced at the end (Verified from source code:
   repo AGENTS.md; BUILD_PIPELINE.md §I; `tools/image_output.sh`).
6. **Rollback.** Before any write, seven partitions are backed up
   read-only with root, each verified by byte count and SHA-256 between
   device and computer; flashing goes through fastbootd on slot `_b`
   with explicit per-target confirmation; the boot chain stays untouched
   (Documented methodology with verified backup procedure: FLASHING.md).

### (b) Theoretical

The ladder generalizes: runtime modules are for fast, reversible
iteration; baking into images is the permanent form and requires full
re-validation of everything the module used to carry. Bake only complete,
hash-verified stages; keep an explicit incomplete marker otherwise. A
permanence step is not done until its rollback path has been exercised.

---

## Stage 10 — Stabilization and security

### (a) What was done and documented in this project

* **SELinux stays enforcing.** The port's acceptance requires the same
  enforcing state as the host; new rules must be justified. The AVC
  workflow: inspect the source context, target label and process type;
  fix mislabeled files first; only then consider a narrow, reviewed
  policy change (Documented methodology: docs/02-yol-haritasi.md §2;
  Documented historical result: TEST_MATRIX.md). The reproducible
  SELinux policy chain (source policy + final CIL merge) is still an
  open reproduction gap (Documented historical result:
  REPRODUCIBILITY_GAPS.md).
* **FBE and ADB authentication were disabled in the test configuration —
  deliberately, and they must not ship.** The release-profile decisions
  for encryption, lock screen, authentication and network debugging are
  a named open task ("Safe release defaults"), and the repack step
  requires explicitly selecting the encryption/vold/secilc profile
  (Documented historical result: REBUILD_ROADMAP.md gap 12;
  REPRODUCIBILITY_GAPS.md; Verified from source code: BUILD_PIPELINE.md §H).
  A development phone with authentication and encryption turned off is
  explicitly not a distributable configuration (Documented historical
  result: GETTING_STARTED.md).
* **Lock screen and fingerprint are deferred** until the
  authentication/encryption design exists (Documented historical result:
  TEST_MATRIX.md).
* **Network debugging** (wireless debugging) was disabled after each test
  session, and network-debugging defaults are part of the safe-defaults
  task (Verified on physical device:
  docs/onyx-s23-uyum-2026-12-15.md; REPRODUCIBILITY_GAPS.md).
* **Stability plan:** three cold boots plus a 24-hour use window with
  sleep/wake, charging, network transitions and hardware tests; each
  issue recorded with time, repro steps and image hashes. "Long idle"
  is recorded as not completed (Documented methodology:
  docs/02-yol-haritasi.md §1.7; TEST_MATRIX.md).
* **Release gate:** the image set must be complete, summaries verified
  and tried on the device; required modules must be stated explicitly. A
  filesystem check, a green CI run or a syntax pass is not a boot test
  (Documented historical result: TEST_MATRIX.md, REBUILD_ROADMAP.md).
* **Bootloader:** remains unlocked on the main device by rule and is
  never relocked; this residual risk is a documented, accepted part of
  the project's security posture (Verified from source code: repo AGENTS.md).

### (b) Theoretical — release profile checklist

A release profile (as opposed to the test profile this project ran)
should, at minimum, re-enable and verify:

| Item | Release requirement |
| --- | --- |
| SELinux | Enforcing; no unreviewed rules; policy chain reproducible from source |
| FBE / encryption | File-based encryption enabled with a validated vold/secilc profile |
| ADB auth | Authentication on; wireless debugging off by default |
| Lock screen | PIN/password + biometrics enrolled and tested after a reboot |
| Verified boot state | Documented (device ships unlocked here; state must be stated) |
| Logs | Personal data scrubbed before sharing (IMEI, IMSI, tokens) |
| Rollback | A tested path back to the previous working state |

---

## Evidence index

Documents and sources cited above:

* `AGENTS.md` (repo root and `release/OneUI-for-onyx/AGENTS.md`)
* `release/OneUI-for-onyx/docs/OVERVIEW.md`
* `release/OneUI-for-onyx/docs/REBUILD_ROADMAP.md`
* `release/OneUI-for-onyx/docs/BUILD_PIPELINE.md`
* `release/OneUI-for-onyx/docs/REPRODUCIBILITY_GAPS.md`
* `release/OneUI-for-onyx/docs/TEST_MATRIX.md`
* `release/OneUI-for-onyx/docs/FLASHING.md`
* `release/OneUI-for-onyx/docs/GETTING_STARTED.md`
* `docs/01-boyut.md`, `docs/02-yol-haritasi.md`
* `docs/onyx-s23-uyum-2026-12-15.md`, `docs/samsung_katmanlari.md`
* `xmos/patch_services.py` (header comments only; no smali content is
  reproduced in this document)

## Unknown / not documented areas

Recorded here so nothing stays hidden:

* FBE/ADB-auth re-enable procedure: the release profile is named as a
  required deliverable but has not been implemented or tested
  (REPRODUCIBILITY_GAPS.md "Safe defaults"). **Not tested.**
* SELinux source-policy and CIL merge recipe — a named reproduction gap.
  **Not documented.**
* Reproducible generators still open: final services chain run,
  SecSettings APK chain, SystemUI patcher, InputReader patcher,
  SurfaceFlinger ELF patch recipe, `ixaudio` runner, audio client SO
  provenance, overlay build automation, DT2W packaging, generic vendor
  packager, support-module standalone boot + rollback validation
  (REPRODUCIBILITY_GAPS.md). **Not documented / Not tested.**
* ext4-family metadata extraction automation. **Not documented.**
* Biometrics (fingerprint/face), basic Bluetooth, donor camera app, auto
  brightness calibration, real charging draw at low battery, long-idle
  consumption. **Not tested.**
* Whether any part of this method transfers to a different OEM.
  **Unknown by construction** — see the scope disclaimer.
