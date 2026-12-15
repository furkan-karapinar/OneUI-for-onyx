# Porting other OEM UIs

How the methodology used in this project - grafting Samsung One UI 8
onto a POCO F7 (onyx) host running Infinity X 3.12 - could be adapted
to other OEM interfaces: One UI, ColorOS, OxygenOS, HyperOS, OriginOS,
MagicOS and Flyme.

**Critical rule of this document:** it contains **no** invented OEM
technical details. No service names, HAL names, extraction steps or
property names are stated for OEMs on which this project holds no
evidence. For each OEM family this document lists only the **areas a
developer must research**, why each area matters, and what the One UI
experience already teaches about that area. Anything OEM-specific that
is not evidenced here is marked **Unknown** and must stay Unknown
until the developer's own evidence says otherwise.

Evidence tags: **Verified** (recorded in this project),
**Theoretical** (reasoned expectation), **Unknown** (no evidence in
this project).

## 1. The worked example in one paragraph

The port replaces the host's three user partitions (`system`,
`system_ext`, `product`) with adapted donor content and keeps the
kernel, vendor, boot chain, recovery and modem/RIL untouched
(Verified, [OVERVIEW.md](OVERVIEW.md)). Every adaptation is driven by
a **recorded failure**, not guesswork: Samsung's `services.jar` calls
Samsung-only services, so each call site that would kill
`system_server` is patched to fail gracefully or to use the host
equivalent - 26 documented steps (Verified,
[OVERVIEW.md](OVERVIEW.md)). Proven fixes were first carried as
**separate KernelSU trial modules** and only later baked into images
(Verified, [HANDOVER.md](HANDOVER.md)). This loop - extract, patch
with assertions, trial on device, bake permanently - is the reusable
methodology; everything OEM-specific inside it is not.

## 2. Research areas every OEM port must cover

These areas are OEM-agnostic. For each: what the One UI on onyx
experience demonstrated, and why the area cannot be skipped for any
other OEM.

1. **Firmware extraction route.**
   One UI evidence: Samsung full packages were obtainable per region
   and extractable into `system`/`system_ext`/`product` images, with
   hashes pinned before use (Verified).
   Why it matters: without a reproducible, hash-locked extraction
   route, nothing downstream is verifiable.
2. **Framework structure.**
   One UI evidence: Samsung framework jars and SystemUI/Settings were
   identified and staged as discrete units (Verified).
   Why it matters: the framework layout determines what "the UI" even
   consists of, and what can be patched independently.
3. **OEM-specific services.**
   One UI evidence: `samsung.android.*` services registered and ran
   inside the guest `system_server`; the failures lived below them
   (Verified).
   Why it matters: killing vs. gracefully degrading when a service's
   provider is absent decides boot loop vs. cosmetic gap.
4. **HAL dependencies.**
   One UI evidence: Samsung HAL expectations (`radio.*`, `wifi.nan`,
   `gnss`, media, Knox/TEE families) were enumerated by static
   VINTF/lib64 scans and logcat lookups; the host served zero
   `vendor.samsung.*` HALs (Verified).
   Why it matters: every OEM layers its own HAL set above standard
   interfaces; the gap must be enumerable before the first boot.
5. **Native library dependencies.**
   One UI evidence: Samsung client libraries needed matched host
   counterparts (audio required the Infinity X audioserver **and**
   client transformation libraries together); device-name assumptions
   were patched in the input reader (Verified).
   Why it matters: native deps bind device names, paths and host
   symbols that differ on every target.
6. **System properties.**
   One UI evidence: the brightness work traced into a host vendor
   property discovered only by static analysis
   (`ro.vendor.display.hwc_set_backlight`) (Verified).
   Why it matters: OEM clients read properties that may not exist or
   mean something different on the host; names must be evidenced,
   never guessed.
7. **Signature requirements.**
   One UI evidence: SecSettings production notes an APK
   signature-block chain as an open task (Verified).
   Why it matters: priv-apps and their permission/signature
   expectations fail package scan if they do not line up.
8. **Security framework.**
   One UI evidence: Knox/TEE dependencies (Pay/Pass, Secure Folder,
   attestation) were identified and **scoped out** entirely
   (Verified).
   Why it matters: security frameworks are device-anchored; pretending
   they port is the fastest route to an untrustworthy build.
9. **Overlays.**
   One UI evidence: the power profile was corrected through an overlay
   produced from the target's own resources (the 6500 mAh profile),
   not the donor's (Verified).
   Why it matters: OEM overlays encode device-specific config;
   carrying donor overlays verbatim produces wrong hardware
   behaviour.
10. **Device feature configuration.**
    One UI evidence: battery health read from the target's Xiaomi
    sysfs nodes; debloat was driven by the target's size budget
    (Verified).
    Why it matters: feature config must describe the **target's**
    hardware, regardless of donor.
11. **Init/boot requirements.**
    One UI evidence: SIM contacts needed a per-slot ready marker; USB
    init recipes were staged from the Infinity X tree (Verified).
    Why it matters: boot-time markers and init wiring differ per
    target; donor rc content does not transfer blindly.

## 3. Per-OEM research plan

For each family: what is safe to say here, and what the developer must
establish from evidence. **Nothing in the "must research" items is a
statement of fact about the OEM's internals.**

### 3.1 One UI (Samsung) - the worked example

Covered by this repository. Start at [OVERVIEW.md](OVERVIEW.md),
[HANDOVER.md](HANDOVER.md), [INPUTS.md](INPUTS.md), root docs
`samsung_katmanlari.md` and `02-yol-haritasi.md`. Known open items:
IMS/VoLTE, Samsung camera, biometrics, NFC feature depth, Play
Integrity behaviour (Verified as open items in
[HANDOVER.md](HANDOVER.md) and root doc `02-yol-haritasi.md`).

### 3.2 ColorOS

Base research questions (all Unknown until checked against real
firmware):

- Extraction route: is a full, unmodified firmware publicly
  obtainable per device/region? Can images be extracted losslessly
  and hash-pinned?
- Framework structure: which partitions carry the UI (system /
  system_ext / product vs. other layouts)?
- OEM services: which framework services are OEM-specific, and what
  kills `system_server` when their providers are absent?
- HAL dependencies: does the donor expect OEM HALs beyond standard
  AIDL/HIDL? Name them from its own VINTF and manifests, not from
  hearsay.
- Security framework: is there a device-anchored security or
  attestation layer that must be scoped out?
- Overlays and RROs: which device-config overlays must be regenerated
  against target hardware?

Background worth stating: ColorOS is OPPO's Android distribution,
related by public product history to OnePlus's OxygenOS. The precise
current degree of code sharing between the two is **Unknown** in this
project and must not be assumed (Theoretical at best).

### 3.3 OxygenOS

Same research questions as ColorOS (section 3.2), plus one:

- Shared base with ColorOS: establish from actual firmware trees how
  much framework and package structure the two share. If they do
  share, one extraction analysis may inform the other - but verify
  per version. (Unknown)

### 3.4 HyperOS

Base research questions: extraction route (obtainability, extraction,
hash pinning of full donor packages - Unknown); OEM services, HALs
and properties (enumerate from the donor's own trees and runtime logs
- Unknown); security framework (identify and scope explicitly -
Unknown).

One target-affinity note, and only this much: this project's target
(onyx) is Xiaomi hardware with a Xiaomi-derived vendor in the host
(Verified - Xiaomi sysfs nodes, `mi_thermald`, Xiaomi display stack
records in the root docs). A HyperOS donor is therefore the one case
in this document where donor and host vendor lineage may align, which
can reduce risk in areas 4-6 - but it is **not** compatibility proof
(Theoretical; see [DONOR_SELECTION.md](DONOR_SELECTION.md), section
2.3).

### 3.5 OriginOS

Base research questions as in section 3.2 (all Unknown). Additional
focus: device feature-configuration depth (area 10) and init/boot
requirements (area 11) for the chosen donor model versus the target.

### 3.6 MagicOS

Base research questions as in section 3.2 (all Unknown). Background
worth stating: Honor's product history is separate from Huawei's
today; how much of that history matters technically for a given
MagicOS version is **Unknown** and must be established from the
firmware itself, not from product history (Theoretical at best).

### 3.7 Flyme

Base research questions as in section 3.2 (all Unknown). Additional
focus: obtainability of full packages for a specific donor model, and
the extraction tooling that works for them.

### 3.8 Cross-OEM rules of engagement

- Never state an OEM-internal fact (service, HAL, property, step)
  without evidence from that OEM's own binaries. Basis: this
  project's own method - patches assert on unknown input, treating a
  failed assertion as an unsupported input needing investigation
  (Verified, [AI_HANDOVER.md](AI_HANDOVER.md)).
- Never carry a patch from one OEM port to another without
  re-deriving its failure record. Basis: the recorded failure is the
  unit of work, and it is OEM- and device-specific.
- Enumerate the OEM HAL gap before the first boot, the same way this
  project did. Basis: static VINTF/lib scans plus logcat lookups
  produced a workable inventory (Verified).
- Scope security frameworks out explicitly, in writing. Basis: the
  Knox scope-out is a documented project decision (Verified,
  `samsung_katmanlari.md`).

## 4. The generic loop

```mermaid
flowchart TD
    A["Extract donor images<br/>losslessly, hash-locked"] --> B["Stage target-owned inputs<br/>(kernel, vendor, RIL and<br/>recovery stay host)"]
    B --> C["Patch with assertions:<br/>recorded failure,<br/>one patch each"]
    C --> D["Trial as isolated module<br/>(rollback = disable<br/>module + reboot)"]
    D --> E{"Verified on device?"}
    E -- no --> C
    E -- yes --> F["Bake permanently<br/>into images"]
    F --> G["fsck + size budget<br/>+ SHA256SUMS"]
    G --> H["Boot + TEST_MATRIX<br/>validation"]
    H -- regression --> C
```

The loop is OEM-agnostic. What changes per OEM is the content of
steps A to C - which is exactly why sections 2 and 3 refuse to
pre-fill them.

## 5. Separation table: what transfers, what does not

### (a) Methods reusable across projects

- **Metadata-preserving extraction** of donor images (unpack with
  metadata, verify integrity, never mutate originals).
  (Verified - `meta_check.py`, unpack flow in `02-yol-haritasi.md`)
- **Assert-based patching** (assert on unknown input; a failed
  assertion is an unsupported input - investigate, never widen
  silently). (Verified - patch chain design,
  [AI_HANDOVER.md](AI_HANDOVER.md))
- **Evidence-driven debugging** (recorded failure, then a single
  patch; first cause separated from symptom repeats). (Verified -
  26-step services chain, log method in `02-yol-haritasi.md`)
- **Staged trials, then permanent bake** (isolated KernelSU module
  first; bake into images only after on-device verification).
  (Verified - [HANDOVER.md](HANDOVER.md))
- **Hash pinning** of every input and output, with preflight
  validation before use. (Verified -
  [firmware-lock.json](firmware-lock.json), preflight tools)
- **One-variable-per-attempt experimentation**, with the rollback
  path defined before flashing. (Verified - `02-yol-haritasi.md`)
- **SELinux enforcing kept as the design goal**; policy changes
  narrow and reviewed. (Verified - [HANDOVER.md](HANDOVER.md))
- **Size budget enforced before flashing** (measure compressed
  outputs, not raw). (Verified - `02-yol-haritasi.md`)
- **Written scope-out** for security frameworks that cannot port.
  (Verified - Knox scope-out)

### (b) Android-version-dependent aspects

- Internal/`@SystemApi` surface the donor framework compiles against:
  re-check per Android version. (Verified as a criterion,
  [DONOR_SELECTION.md](DONOR_SELECTION.md) section 2.1)
- AIDL vs. HIDL mix and interface versions in the donor's HAL
  clients: the version set changes per Android release. (Verified as
  a check, DONOR_SELECTION section 2.5)
- Available standard paths (e.g. `IRadioMessaging`) that an OEM gap
  can be routed onto: the SMS fix used a standard path present in
  this Android version. (Verified)
- Toolchain pins (SDK, Build Tools, NDK): match the platform, not the
  donor's history. (Verified - API 36 pins)

### (c) SoC-dependent aspects

- SoC-family similarity: a risk reducer only, never compatibility
  proof. (Verified - zero `vendor.samsung.*` HALs on a Qualcomm
  host)
- Vendor display/power/composer client code and its properties:
  discovered by static analysis of the **host vendor**, per target.
  (Verified - libsdmdal investigation)
- Radio interface family the OEM wraps: Samsung's Seh wrappers were
  routed onto standard interfaces of the host's Qualcomm RIL.
  (Verified)
- Vendor audio/HAL topology: required a matched host audioserver plus
  client library set. (Verified)

### (d) Target-device-dependent aspects

- Partition group sizes and image format (EROFS here): measured per
  target before donor commitment. (Verified - 24,514,560-byte
  debloat)
- Device feature configuration (battery, thermal, display nodes):
  the target's own sysfs and vendor config, never the donor's.
  (Verified - Xiaomi nodes, 6500 mAh profile)
- Input device naming and touch mapping: target-specific; patched in
  a donor native library. (Verified)
- Slot layout, boot markers, per-slot readiness state:
  target-specific. (Verified - `sim2_db_ready` slot marker)
- KernelSU/root integration and its interplay with patches:
  target-specific. (Verified)

### (e) OEM-dependent aspects

- Firmware packaging and extraction route: fully OEM-specific; for
  all families other than Samsung, Unknown.
- OEM service set and their failure behaviour on absence:
  OEM-specific; enumerate from the donor's own binaries.
- OEM HAL layer above standard interfaces: OEM-specific; enumerate
  before the first boot.
- OEM security framework depth (attestation, pay/wallet, secure
  folder equivalents): OEM-specific; scope out in writing.
- Overlay/RRO conventions and device-config encoding: OEM-specific;
  regenerate against target hardware.
- Signature and priv-app expectations: OEM-specific; establish per
  donor.

### (f) One UI-on-onyx-specific patches that must NOT be copied
elsewhere

- **HWC direct backlight property**
  (`ro.vendor.display.hwc_set_backlight` before Composer start):
  binds the target's Xiaomi display stack internals; meaningless on
  any other vendor.
- **Audio client transformation-library remap ("patch 22") plus the
  host audioserver pairing**: matches Samsung audio clients to the
  Infinity X onyx audio HAL topology specifically.
- **`patch_telephony` Seh-to-`IRadioMessaging`/AOSP routing**:
  derived from Samsung's own radio call sites; another OEM has
  different call sites.
- **DeX touch name mapping in `libinputreader` plus the virtual
  `sec_touchpad`**: encodes onyx input device names and a
  Samsung-specific virtual device concept.
- **Onyx power RRO** (6500 mAh, 2+3+2+1 profile) from the target's
  own overlay: describes onyx hardware; carrying it to another device
  states false hardware facts.
- **`sim2_db_ready` per-slot publish and the Samsung Contacts reload
  sequence**: derived from Samsung Contacts behaviour on this
  dual-SIM target.
- **`restricted_networking_mode=1` UID-restriction correction**:
  found in this project's user state under specific conditions; a
  setting-level symptom, not a portable patch.
- **Quick Share folder UID ownership repair**: UID ownership is
  device- and user-data-specific; it must not be copied across
  devices. (Verified caveat, [HANDOVER.md](HANDOVER.md))
- **Any of the `tools/oneui_*` trial modules as a bulk set**: trials
  are stage-specific and mutually incompatible in parts. (Verified
  caveat, [HANDOVER.md](HANDOVER.md))

## 6. Final caution

For every OEM family in section 3 other than One UI, **every**
OEM-specific claim in any future work must be re-derived from that
OEM's own firmware and runtime evidence, tagged, and recorded with
the same discipline this repository uses: pinned inputs, asserted
patches, staged trials, written scope-outs, and an explicit Unknown
list. The absence of details in this document is not an omission -
it is the method.
