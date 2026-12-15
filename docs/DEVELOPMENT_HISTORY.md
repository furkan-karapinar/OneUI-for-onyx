# Development history — OneUI-for-onyx

A chronological history of the project, reconstructed from dated
records only: the repository's git history, the brief series
(`docs/brief-01..06`), the takeover record and the dated session
documents. Where an exact date is unknown, relative chronology or
"Unknown date" is used — no dates are invented.

## Timeline at a glance

| When | Milestone | Primary source |
| --- | --- | --- |
| 2026-12-12 | Takeover trials begin; crash-fix numbering starts (7th takeover and later recorded) | `xmos/patch_services.py` comments |
| 2026-12-13 | Size budget computed; device read-only facts recorded; repo initialized | `docs/01-boyut.md`, `docs/03-flas-plani.md`, `git d4f49cd` |
| Brief 01 → 03 | Build tooling: unpack/repack/size check, metadata validator | `docs/brief-01-tools.md` … `brief-03-meta-check.md` |
| Brief 04, 05 | Roadmap document; system-as-root correction | `docs/brief-04-yol-haritasi.md`, `docs/brief-05-system-as-root.md` |
| 2026-12-13 | First takeover boots stabilize on the Infinity X host (CE-storage crash families fixed) | `xmos/patch_services.py` steps 15–17 |
| 2026-12-13 | Flash/rollback plan written | `docs/03-flas-plani.md`, `docs/brief-06-flas-plani.md` |
| 2026-12-14 01:49 | Working takeover snapshot committed | `git 1bd36d2` |
| 2026-12-14 | Call audio, SMS, signal bars fixed in takeover; Knox error fix; ROM-01 plan; backups | `docs/PROJE_DURUMU.md`, `docs/knox-error-fix.md`, `docs/ROM-01-plan.md` |
| 2026-12-14 (night) | First permanent flash: early-reset bootloop; control experiment boots Infinity X | `docs/ROM-01-plan.md` §4 |
| 2026-12-14 22:43 | Call audio / speaker / SMS-IMS commit | `git 5d986da` |
| 2026-12-14 21:20–23:35 | Baked-ROM loop: audio chain, Bluetooth crash, music volume, A2DP codec | `docs/DEVIR-codex.md` |
| 2026-12-14 | Crash-test day: DeX/SystemUI launcher query trial verified | `docs/rom-crash-test.md` |
| 2026-12-15 01:22–02:06 | NFC on; camera/flashlight substitute; AOD; double-tap-to-wake | `docs/DEVIR-codex.md` |
| 2026-12-15 | Brightness (sensor clock, composer backlight), daily-use verification, DeX touchpad, battery/RRO, image output infrastructure | dated `docs/*-2026-12-15.md` |

## Phase 0 — first idea and firmware selection

The first idea, planning and firmware choice are **Not documented** as
dated events; the earliest dated project documents already assume the
final identity (One UI 8 donor on an Infinity X 3.12 host on onyx).
The donor build is recorded as
BP2A.250605.031.A3.S911BXXS9EZCI in `docs/PROJE_DURUMU.md`; the reason
for choosing the S23 donor is Not documented (see
FIRST_BOOT_GUIDE.md §2).

## Phase 1 — budget, tooling and plans (2026-12-13, brief series)

- **Size budget (2026-12-13).** Super partition 11,811,160,064 B;
  group max 11,806,965,760 B; partitions kept from Infinity X
  (odm/vendor/vendor_dlkm/system_dlkm) consume 2,944,212,992 B; the
  raw donor trio is 8,887,267,328 B — about 24.5 MB over budget. So
  repacking was mandatory from day one (`docs/01-boyut.md`).
- **Brief 01 (build tooling).** `tools/setup_wsl.sh`,
  `tools/unpack.sh`, `tools/repack.sh`, `tools/size_check.py`,
  `tools/debloat.txt` specified; WSL Ubuntu, erofs-utils, ext4
  workspace requirement defined (`docs/brief-01-tools.md`).
- **Brief 02 (tool fixes).** Review findings fixed: workspace moved to
  WSL ext4 (NTFS loses uid/gid/xattrs/symlinks), sudo for ownership
  preservation, fs_config/file_contexts generated from the real tree,
  `-T` fixed timestamps (`docs/brief-02-tools-fix.md`). Exact date:
  Unknown date (relative: same period as brief 01).
- **Brief 03 (metadata validator).** `tools/meta_check.py` +
  unittest suite; repack runs it before `mkfs.erofs` because a broken
  metadata line means a phone that will not boot
  (`docs/brief-03-meta-check.md`). Unknown date.
- **Brief 04 (roadmap).** `docs/02-yol-haritasi.md` written: staged
  plan (image prep → debloat → first boot → hardware → Samsung
  services → integrity → stability), Treble/port risks, log
  collection, safety rules (`docs/brief-04-yol-haritasi.md`).
- **Brief 05 (system-as-root).** Real-image finding: the One UI system
  image root is a full Android root (binds at `/`), so the metadata
  generators had to stop prefixing system paths with `system/`; tests
  added (`docs/brief-05-system-as-root.md`). Unknown date.
- **Brief 06 (flash plan).** `docs/03-flas-plani.md` written from
  device facts read on 2026-12-13: slot `_b`, KernelSU on
  `init_boot_b`, SELinux enforcing, super layout, backup procedure for
  seven partitions, fastbootd flash order, format-data warning,
  rollback paths (`docs/brief-06-flas-plani.md`).
- **Repo initialized.** Commit `d4f49cd` "init",
  2026-12-13 16:14 (+03).

## Phase 2 — takeover trials (2026-12-12 → 2026-12-13)

The takeover numbering in `xmos/patch_services.py` comments is the
crash-fix chronology. The first recorded events are the **7th
takeover** (camera worker crash) and onwards, all on 2026-12-12;
attempts 1–6 are implied by the numbering but their content is Not
documented.

| Takeover (date) | What it revealed | Fix |
| --- | --- | --- |
| 7th (2026-12-12) | Camera worker boot-phase crash killed system_server | patch_services step 5 |
| 9th (2026-12-12) | Lock-settings super-key init conflict killed system_server | step 6 |
| 11th (2026-12-12) | Weaver slot enrollment by an unsecured guest user | step 7 (user-requested 2026-12-12) |
| 13th–20th (2026-12-12) | USB re-enumeration froze the phone at boot completed | step 9 |
| 21st (2026-12-12) | lmkd-dump deadlock + watchdog | step 8 |
| 22nd (2026-12-12) | HAL-stop alternative also hit the watchdog | step 9 refined |
| 27th (2026-12-12) | Guest re-setting host boot props froze the phone | step 10 |
| 32nd (2026-12-12) | vold/PDP failure led to user-data destroy and a sysrq kernel panic | step 11 |
| 33rd (2026-12-12) | Recovery wipe call (a near-miss factory reset) | step 12 |
| 36th (with 11th) | Rollback-resistant SP keys invalidated over sessions | step 13 |
| 37th (2026-12-12) | ANR-time dump calls killed system_server | step 14 |
| — (2026-12-13, Infinity X host) | Guest vold without CE storage keys killed system_server | steps 15–16 |
| — (2026-12-13) | Samsung camera died at launch: audio permission-controller AIDL code mismatch | step 17 |

The earliest comments describe the host as "HyperOS" (steps 5, 6, 7),
while step 15 says "Infinity X host, 2026-12-13". The host change
itself is Not documented outside these comments.

## Phase 3 — working takeover (2026-12-14)

- **Working snapshot committed** (`git 1bd36d2`,
  2026-12-14 01:49): "xmos takeover scripts, patch tools ... Calls
  with speaker/volume routing, SMS, mobile data and signal bars
  verified on device."
- **Call audio (G2).** patch_services step 22
  (`xmos.audio.communication_strategy` fallback) plus the hostabi
  remap fixed call audio, speaker/handset switch and call volume;
  user verified (`docs/PROJE_DURUMU.md`, `docs/ONEUI_TAKEOVER_KAYIT.md`).
- **SMS and signal bars.** `patch_telephony.py` sends CS SMS via the
  AOSP IRadioMessaging path; SMS sending user-verified. Signal bars
  fixed by a SignalStrengthController fallback (`docs/PROJE_DURUMU.md`).
- **Knox error fix.** Knox state queries now return healthy local
  answers instead of errors; TEE/attestation and Samsung Pay paths
  untouched (`docs/knox-error-fix.md`). Unknown date within
  2026-12-14 (relative: takeover phase).
- **Triage records.** `docs/hata-triyaj.md` (guest log triage with
  priorities: NFC ANR loop, SystemUI recents policy crash, lmkd
  protocol, IQesdSys/CitSensor waits) and `docs/rom-crash-test.md`
  (crash counting methodology, DropBox history, DeX trial: the
  SystemUI launcher-provider query fix kept SystemUI alive across two
  boots with a clean crash buffer). rom-crash-test is titled
  "14 December".
- **Takeover record finalized** (`docs/ONEUI_TAKEOVER_KAYIT.md`,
  2026-12-14): full file locations, relaunch/rollback procedures, and
  the working/open-items list summarized in FIRST_BOOT_GUIDE.md §7.

## Phase 4 — the move to a permanent ROM (2026-12-14)

- **ROM-01 plan** (`docs/ROM-01-plan.md`, 2026-12-14): the
  takeover-to-ROM patch mapping (carry as-is vs. takeover-only and
  dropped), bake/bake-inputs, offline VINTF/sepolicy checks, backup
  gates, flash with per-step owner approval.
- **Bake infrastructure.** `tools/rom_bake.sh` written; a
  `ONEUI_BAKE` hook added to `repack.sh`; stage inputs under
  `out/rom/stage/`; Infinity X IMS files pulled from the device host
  into `stage/host/` (`docs/ROM-01-plan.md` §İlerleme).
- **Sepolicy blocker found and fixed.** onyx vendor policy used
  permissions absent from Samsung's platform policy; secilc failed,
  which would have prevented boot. `tools/patch_sepolicy_classes.py`
  aligns the class declarations; the split policy compiled cleanly on
  device (`docs/ROM-01-plan.md` §2 Sepolicy).
- **VINTF.** Samsung framework matrix ↔ onyx vendor manifest: no
  missing mandatory HALs (`docs/ROM-01-plan.md` §2 VINTF).
- **Backups (2026-12-14).** Seven partition images (system_b,
  product_b, system_ext_b, vbmeta_b, vbmeta_system_b, boot_b,
  init_boot_b) backed up with SHA-256 verification; personal backup
  dated 2026-12-14; snapshot state "none" (`docs/ROM-01-plan.md` §3).
- **AVB decision.** vbmeta_b flags already 3 (verity/verification
  disabled during Infinity X install); no vbmeta flash needed; the
  on-device "locked" property value identified as the ROM's spoof
  (`docs/ROM-01-plan.md` §AVB).
- **First permanent flash — failed boot (night of 2026-12-14).**
  fastbootd: unlocked=yes, slot b, no snapshot; system_b, product_b,
  system_ext_b written; boot/init_boot/vbmeta/vendor untouched.
  Two tooling traps recorded: old fastboot 31.0.3 corrupts >4 GB
  transfers (SDK fastboot 37 used instead), and `fastboot -w` leaves
  /metadata raw (formatted with make_f2fs in recovery). Result: One
  UI reset very early (Samsung init: logo → white screen → reset;
  Infinity X init: reset without white screen); pstore empty; the
  staged-marker instrumentation plan was written. Control experiment:
  restoring the Infinity X images booted to the setup wizard — the
  failure was isolated to the One UI image set. Reports:
  `out/rom/bootloop_rapor.md`, `out/rom/bootloop_rapor2.md`
  (`docs/ROM-01-plan.md` §4).
- **Build/flash loop established** (`docs/DEVIR-codex.md`,
  "Derleme ve deneme döngüsü"): `tools/dene.sh` builds, repacks,
  flashes system_b in fastbootd and boots with environment-gated
  logging; staged `write /metadata/xm_N_*` markers in the Samsung
  init.rc localize the early reset; `tools/payload_extract.py` added.
  Key decisions: FBE removed from `fstab.qcom`; QTI USB gadget HAL
  disabled in vendor; ext4 rejected (does not fit super); images stay
  EROFS with a KernelSU dev module for runtime fixes.
- **Commit `5d986da`** (2026-12-14 22:43): "call audio, speaker
  routing, SMS/IMS fixes" — QTI IHalAdapterVendorExtension service
  with SELinux rules, audiopolicy transaction remap 86/87 → 95/96,
  ImsResolver default to org.codeaurora.ims + Infinity X
  CarrierConfig + IMS RRO, `persist.sys.omc.*` labeling, bake/flash
  tooling. Device-verified: call audio both ways, speaker toggle,
  incoming SMS.

## Phase 5 — feature fixes on the baked ROM (2026-12-14 evening → 2026-12-15 early)

All timestamps below are local, from `docs/DEVIR-codex.md` updates:

| Time | Fix | Detail |
| --- | --- | --- |
| 21:20 | Audio + SystemUI launcher fix baked | Verified with modules disabled; trap: system_ext build.prop overrode the ihaladapter property → system_server watchdog → recovery; rom_bake forces it false in system_ext |
| 22:20 | Call audio QTI extension + speaker remap | `qtiaudiohalvendorextn` added; missing 86/87 → 95/96 remaps in audiopolicy hostabi applied |
| 22:40 | SMS/IMS | ImsResolver → org.codeaurora.ims; carrier config swap; `persist.sys.omc.*` property type so com.android.phone stops crashing; user verified incoming SMS immediate across reboot |
| 23:15 | Bluetooth enable crash | patch_services step 23 (receiver export flags: pre-U behavior for system uids); Bluetooth state ON, no FATAL |
| 23:35 | Media volume | step 24: STREAM_MUSIC via setStreamVolumeIndex (Samsung fine-volume parameter unknown to host APM); APM MUSIC speaker 09, bt_a2dp 08 |
| 01:22 (12-15) | Bluetooth A2DP audio | step 25: BtHelper.getCodec returns the real codec instead of Samsung's offload format 0x200000 |
| 01:32 | NFC on | RRO `enable_oem_extension=false` (Samsung NfcService waited on SecNfc, which found no kernel node); `services-nfc.jar` staged via module; MIFARE Classic read user-verified |
| 01:52 | Camera/flashlight | Samsung Camera still broken (cameraId 56); Open Camera used; flashlight brightness scaled ×20 in SystemUI; Galaxy Store + 4 Facebook packages removed for user 0 |
| 02:06 | AOD + double-tap wake | AOD clock set always-on; dt2w helper app + init rc; patch_services step 26 (edge-lighting delay skip for xmos wake locks) |

After any system flash, the dev module's checksums rows for
`/system/framework/services.jar` must be updated or the module refuses
to mount (`docs/DEVIR-codex.md` 02:06 warning).

## Phase 6 — brightness, daily use, DeX, battery (2026-12-15)

- **Brightness.** The brightness slider did not move the panel. Static
  analysis located a conditional direct-backlight path in the Xiaomi
  composer (`ro.vendor.display.hwc_set_backlight`); a one-boot trial
  (`tools/oneui_backlight_trial`) set the property and the user then
  verified physical slider brightness
  (`docs/backlight-hwc-2026-12-15.md`, `docs/onyx-s23-uyum-2026-12-15.md`).
  A separate sensor-time bug (`mLastObservedLuxTime` ~15 min in the
  future) was fixed by `xmos/patch_brightness_clock.py`
  (uptimeMillis conversion), delivered as a candidate services.jar
  (`docs/brightness-clock-2026-12-15.md`). Automatic brightness
  remained deferred by user preference.
- **Daily-use verification**
  (`docs/gunluk-kullanim-dogrulama.md`, 2026-12-15): three module boots,
  SELinux enforcing; speaker PCM tests; Bluetooth A2DP media, volume
  and AVRCP commands; two-way call audio on handset/speaker/BT SCO;
  front/back Camera2 preview plus Samsung Camera rear link; 1600 PCM
  mic samples; sensors; Wi-Fi; SIM/LTE registration; USB/charging.
  Open: VoLTE/Wi-Fi calling, physical PIN/fingerprint unlock, NFC
  settings crash (reproducible NfcAdapter null), MTP/fast charge/OTG.
  About 250k log lines before the NFC settings test showed no Java or
  native crash, ANR or watchdog.
- **DeX touchpad** (`docs/rom-gerileme-2026-12-15.md`): the virtual
  `sec_touchpad` device made Android recognize MOUSE/TOUCHPAD sources;
  HOVER_MOVE on the external display; user verified movement, click
  and two-finger scroll. Packaged as the
  `tools/oneui_dex_touchpad` KernelSU module (checks hashes at boot;
  does not perform the old module's SELinux/bind-mount work).
- **Battery / onyx identity.** Settings battery screen shows 94%
  health, 6500 mAh, 346 cycles via the `oneui_settings_battery`
  SELinux read rules; power-profile RRO (`tools/oneui_onyx_power`)
  supplies the 6500 mAh / 2+3+2+1 profile from the Global APK; charge
  protocol probing tool added (`tools/onyx_charge_probe.sh`) —
  reported values (USB PD/PPS) are measurements, not guaranteed draw
  (`docs/rom-gerileme-2026-12-15.md`,
  `docs/onyx-s23-uyum-2026-12-15.md`).
- **Regression-day fixes.** Restricted-networking mode disabled
  (apps regained network), SIM-2 contacts via `sim2_db_ready`,
  Galaxy Store disabled and added to `tools/ayiklama.txt`,
  SecSettings APK (hides EID/Music Share/auto headphone switch)
  reconciled into the stage tree, Quick Share work folders re-owned
  (`docs/rom-gerileme-2026-12-15.md`).

## Phase 7 — image build infrastructure and current state

- **Timestamped image outputs** (`docs/imaj-ciktilari.md`,
  `tools/image_output.sh`): every build gets a fresh
  `YYYY-MM-DD_HH-MM_SS_<name>` directory (Turkey time), an
  `.incomplete` marker until done, and `SHA256SUMS`; `dene.sh` consumes
  its own build folder; no silent reuse of older folders.
- **Reproducible candidates.** `tools/build_audio_rom_candidate.sh`
  re-applies the verified audio JAR and Bluetooth XML onto fresh
  system/vendor images with hash-gated inputs and a size check
  (`docs/rom-gerileme-2026-12-15.md`,
  `docs/gunluk-kullanim-dogrulama.md`).
- **Release packaging.** The `release/OneUI-for-onyx` tree (this
  documentation set) contains the patch tools, module sources, build
  pipeline docs, firmware lock and reproducibility-gap records; the
  private takeover scripts remain excluded (FIRST_BOOT_GUIDE.md §4).

### Current state (as of the last record, 2026-12-15)

| Area | State |
| --- | --- |
| Boot | Baked ROM boots; three normal boots verified with the support module (`docs/gunluk-kullanim-dogrulama.md`) |
| Working | Calls (two-way audio, speaker, BT SCO), SMS (verified), LTE, Wi-Fi, sensors, camera preview paths, flashlight, NFC read, media/BT audio, DeX touchpad, AOD clock, dt2w |
| Open | VoLTE/IMS registration, physical PIN/fingerprint unlock cycles, NFC settings crash, auto brightness, MTP/fast charge/OTG, module-less long-run stability, per `docs/gunluk-kullanim-dogrulama.md` open column |
| Out of scope | Knox integrity/attestation, Samsung Pay/Secure Folder (`docs/CODEX_CONTEXT.md`) |

## Explicitly not dated

- Brief 01–05 individual authoring dates (only their sequence and the
  2026-12-13 device facts cited inside brief 06 anchor the period).
- The knox-error-fix work date (relative: during the takeover phase).
- Host transition HyperOS-family → Infinity X (see
  FIRST_BOOT_GUIDE.md §4).
- Takeover attempts 1–6 individually.
