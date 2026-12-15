# Donor selection for OEM UI ports

How to choose the donor device and firmware when porting an OEM user
interface onto a different device. The criteria below are written for
any port project; the worked example is this repository's choice of
the Samsung Galaxy S23 SM-S911B (One UI 8) as the donor for the POCO
F7 (onyx) running Infinity X 3.12.

Evidence tags used in this document:

| Tag | Meaning |
| --- | --- |
| Verified | Confirmed in this project's source code, patch chains or device records |
| Theoretical | Reasoned expectation, not confirmed in this project |
| Unknown | No recorded evidence; must be investigated before relying on it |

## 1. Why donor choice dominates project risk

A donor port grafts an OEM userland onto a host that was built for
different hardware. Every mismatch becomes a runtime translation task.
This project's own records show the scale: the Samsung `services.jar`
needed a 26-step patch chain because its call sites expect
Samsung-only services that do not exist on the Infinity X host
(Verified, see [OVERVIEW.md](OVERVIEW.md)), and the Samsung HAL
inventory lists hardware groups from audio to Knox whose expectations
each had to be routed, stubbed or scoped out (Verified, see root doc
`samsung_katmanlari.md`).

A poorly chosen donor does not fail at download time. It fails weeks
later as an unbounded series of runtime crashes, each of which looks
like a porting bug but is actually a compatibility gap that was
knowable before the first flash.

## 2. Selection criteria

### 2.1 Android version and API level alignment

The donor's Android version should match the host's Android version
exactly, or differ only within one minor release that has been
checked. The framework, `services.jar`, SystemUI and Settings of the
donor are compiled against the internal and `@SystemApi` surface of a
specific Android version. A donor one version older or newer calls
internal APIs that may have changed signature, been removed, or
changed behaviour.

In this project both sides are Android 16: the Infinity X 3.12 base
and the One UI 8 donor (Verified,
[firmware-lock.json](firmware-lock.json)). The toolchain record fixes
API 36, Build Tools 36.0.0 and NDK 28.2.13676358 (Verified,
[INPUTS.md](INPUTS.md)). Matching the Android version is the single
highest-value filter in donor selection.

Practical rule: align `ro.build.version.sdk` and the major framework
version first. Security patch level may differ between donor and
host; that is tolerable (here: donor build ID BP2A.250605.031.A3
against host security patch 2026-08-01, Verified) but record it.

### 2.2 CPU ABI and 64-bit-only targets

The donor userland must be loadable by the host's CPU. Modern
flagship donors and hosts are typically 64-bit-only, which simplifies
this criterion to "both sides are arm64" - but it must be checked,
not assumed. If the donor ships 32-bit libraries and the host kernel
and vendor do not support 32-bit execution, every affected donor
binary fails to load at boot.

In this project the ported content includes 64-bit native libraries
such as `system_ext/lib64/libimscamera_jni.so` (Verified,
[INPUTS.md](INPUTS.md)), and the host audio adaptation works between
Samsung 64-bit client libraries and the Infinity X audioserver
(Verified, [HANDOVER.md](HANDOVER.md)). Whether either device retains
any 32-bit path is not recorded in the project docs (Unknown) - the
port never relied on one.

Additional ABI concern: the donor's native libraries may carry device
name expectations (for example this project had to patch Samsung's
`libinputreader.so` for the onyx touch input name mapping, Verified,
[INPUTS.md](INPUTS.md)). ABI compatibility makes the library load; it
does not make device-specific string and path expectations match.

### 2.3 SoC family similarity - and why it is NOT a guarantee

A donor from the same SoC family as the host reduces one specific
risk: the OEM's glue code for that SoC (radio interfaces, display
composer clients, power hints) will follow interfaces the host vendor
can plausibly satisfy. It does **not** guarantee compatibility, for
three reasons that this project documented in detail:

1. **OEM-specific HAL layers sit above the SoC interfaces.** The One
   UI userland expects Samsung's own HAL set (`radio.sim`,
   `radio.messaging`, `radio.network`, `wifi.nan`, `gnss`, `hyper`,
   media converter/codec services, Knox/TEE services and more). The
   Infinity X host serves **zero** `vendor.samsung.*` HALs (Verified,
   root doc `samsung_katmanlari.md`). SoC similarity did not change
   that; every one of those expectations had to be routed to a
   standard or host path, scoped out, or left broken (SMS over the
   standard `IRadioMessaging` path was verified working; IMS/VoLTE
   and the Samsung camera app were not, Verified).
2. **Security and TEE dependencies are device-anchored, not
   SoC-anchored.** Samsung Knox components (`tlc.kg`, `vaultkeeper`,
   `skpm`, `drk`, and related services) depend on Samsung's trusted
   application environment, which no host vendor can serve. This
   project scoped Knox, Samsung Pay/Pass and Secure Folder out
   entirely (Verified, `samsung_katmanlari.md`).
3. **Display and power paths run through vendor-private native
   code.** The brightness work in this project traced Samsung client
   behaviour into the host's Xiaomi `libsdmdal.so`/`libsdmcore.so`
   internals and a vendor property
   (`ro.vendor.display.hwc_set_backlight`) that had to be discovered
   by static analysis of the host vendor (Verified, root doc
   `onyx-s23-uyum-2026-12-15.md`). This kind of dependency is
   invisible in any donor-side compatibility check.

Stated plainly: **the same SoC alone does NOT guarantee
compatibility.** It only shortens the list of plausible translations.
The Samsung S23 donor and the onyx host are both Qualcomm-based
platforms in this project's working records (Verified for the host's
Qualcomm RIL and vendor stack, [HANDOVER.md](HANDOVER.md); the
donor's exact SoC model is not recorded in the project docs -
Unknown), and the project still accumulated a 26-step services patch
chain, a telephony patch set, an audio client-library remap and a
display property investigation.

### 2.4 Kernel interface and vendor interface (VINTF) expectations

The donor framework declares what HAL versions and interfaces it
binds to (its framework compatibility matrix). The host device
declares what it serves (its VINTF manifest). Before any boot
attempt, compare them: a mandatory interface missing on the host side
is a boot blocker, not a missing feature.

This project's roadmap makes this an explicit gate: compare the
framework compatibility matrix against the device VINTF manifest and
the device matrix against the framework manifest, and do not proceed
to a boot attempt with a mandatory interface missing (Verified as the
project's method, root doc `02-yol-haritasi.md`). Related checks in
the same gate: vendor API level, VNDK presence and linker-symbol
compatibility when a donor library binds into vendor code.

Also check the init/service expectations: this project observed that
service start failures report the requested HAL name, instance and
version, which is the practical way to enumerate what the donor
framework waits for (Verified as the recorded symptom pattern,
`02-yol-haritasi.md`). A missing service's empty init state and
boottime properties were observed but must not by themselves be read
as "the HAL is missing" (Verified as a documented caveat).

### 2.5 AIDL and HIDL versions

Modern OEM frameworks mix AIDL and HIDL HAL clients, and each
declaration pins an interface version. Two checks matter:

- **Interface type and version of every HAL the donor framework
  binds.** A version mismatch fails the service even when a host HAL
  exists. Status: requests observed at runtime include name, instance
  and version (Verified, `02-yol-haritasi.md`).
- **AIDL backends and NDK/stable runtime availability on the host.**
  An AIDL HAL the host never started cannot answer, and its absence
  must be distinguished from misconfiguration. Status: a host AIDL
  display service (`vendor.displayfeatureaidl-hal`) had an available
  manifest and binary but was never observed started; the cause was
  **not** concluded from that alone (Verified as an open
  investigation).

Do not assume a service name alone proves protocol support. This
project recorded that a registered service name does not verify that
the peer speaks the expected protocol (Verified, charging-probe
section of `onyx-s23-uyum-2026-12-15.md`).

### 2.6 OEM framework dependencies

The donor's framework jar set, services, priv-apps and their
permission XMLs form a web of cross-references. Removing one member
can cascade. Evaluate:

- Which framework services are OEM-specific and how the donor behaves
  when their providers are absent. In this project the
  `samsung.android.*` services (AOD, Knox, Wi-Fi, Telecom, Game,
  Cover, SPen families) run and register inside the guest
  `system_server` and were not themselves the failure point; the
  failures lived in the vendor HALs underneath them (Verified,
  `samsung_katmanlari.md`).
- Where the framework catches absence gracefully and where it kills
  the process. This is the difference between a cosmetic gap and a
  boot loop, and it is discoverable only by reading the donor code
  paths - this project's patch approach patches call sites that would
  kill `system_server` to fail gracefully or use the host equivalent
  (Verified, 26-step chain, [OVERVIEW.md](OVERVIEW.md)).
- Priv-app permission coverage: a priv-app with a missing
  `privapp-permissions` XML fails package scan. The project keeps
  such permission XMLs alongside the priv-apps it stages (Verified,
  [INPUTS.md](INPUTS.md)).
- SELinux policy coupling: donor policy expects donor file labels and
  service contexts. This project keeps enforcing mode as the design
  goal and merges policy with patch rules (`plat_sepolicy_xmos.cil`,
  Verified, [INPUTS.md](INPUTS.md)).

### 2.7 Native library dependencies

Donor APKs and JARs bind native libraries that may themselves bind
device- or vendor-specific symbols. Map, for each donor native
library you intend to carry:

- Its ELF dependencies and whether the host provides them.
- Symbols it requires from host libraries (linker errors name the
  missing symbol and requesting library - Verified as the project's
  diagnostic method, `02-yol-haritasi.md`).
- Device-name and path assumptions inside it (the input-reader and
  audio client work in this project both turned on such assumptions,
  Verified, [HANDOVER.md](HANDOVER.md)).
- Whether a host-side counterpart must run with it as a matched set -
  here the audio fix required the Infinity X audioserver **and** the
  matching client transformation libraries together (Verified,
  [HANDOVER.md](HANDOVER.md)).

### 2.8 Partition sizes and image format

The donor userland must physically fit the host's dynamic partition
group, and must be repackable into the format the host kernel reads.

In this project the initial three-image total was 8,887,267,328 bytes
against a budget of 8,862,752,768 bytes for the
`qti_dynamic_partitions` group on slot `_b` (virtual A/B), so a
minimum of 24,514,560 bytes had to be recovered by debloating before
the first candidate (Verified, root doc `02-yol-haritasi.md`, size
section). Lesson: run the size budget **before** selecting a donor
version - some donor versions are simply too large.

Image format: the host consumes EROFS; the project extracts donor
images, unpacks with metadata preserved, and repacks, verifying with
`fsck.erofs` and confirming kernel EROFS support if the compression
choice changes (Verified, `02-yol-haritasi.md` and the build flow in
[OVERVIEW.md](OVERVIEW.md)). A donor in a format you cannot extract
losslessly (metadata, SELinux labels, capabilities) is disqualified
before compatibility is even discussed.

### 2.9 Donor firmware obtainability and extractability

A donor that cannot be obtained reproducibly is not a donor. Check:

- Is a full, unmodified firmware package publicly obtainable, and can
  its identity be pinned (AP/CSC or equivalent identifiers, build
  ID)?
- Can the download be hash-locked? A download page showing the same
  file name does not prove byte equality - this project pins both
  archives by SHA-256 and validates with a preflight tool (Verified,
  [firmware-lock.json](firmware-lock.json), [INPUTS.md](INPUTS.md)).
- Does the package contain the full image set (not an incremental or
  web-only payload), and are the images extractable with available
  tooling?
- Is the donor expected to remain available? Prefer package families
  with long official support windows.

## 3. Decision flow

```mermaid
flowchart TD
    A["Candidate donor identified"] --> B{"Android version<br/>matches host?"}
    B -- no --> X["Reject"]
    B -- yes --> C{"Obtainable and<br/>hash-pinnable?"}
    C -- no --> X
    C -- yes --> D{"Images extractable<br/>losslessly?"}
    D -- no --> X
    D -- yes --> E{"Fits host partition<br/>budget (measured)?"}
    E -- no --> X
    E -- yes --> F{"VINTF mandatory<br/>interfaces satisfiable?"}
    F -- no --> X
    F -- yes --> G["Enumerate OEM HAL,<br/>TEE and native-lib<br/>expectations"]
    G --> H{"Each expectation:<br/>host path, standard<br/>path, stub or scoped out?"}
    H -- no --> X
    H -- yes --> I["Accept as donor;<br/>record Unknowns and<br/>start the patch ledger"]
```

Note what the flow does **not** contain: any box reading "same SoC,
therefore compatible". SoC family enters only at step G, where it
shortens the list of plausible host paths.

## 4. Why SM-S911B was chosen here

### 4.1 Reasons supported by this repository's evidence

1. **Android version alignment.** Donor One UI 8 on Android 16; host
   Infinity X 3.12 on Android 16.
   Evidence: [firmware-lock.json](firmware-lock.json) (Verified).
2. **Toolchain alignment at API 36.** Build Tools 36.0.0, NDK
   28.2.13676358.
   Evidence: [INPUTS.md](INPUTS.md) (Verified).
3. **Identity fully pinnable.** AP S911BXXS9EZCI, CSC S911BOXM9EZCI
   (OXM), EUX region, build ID BP2A.250605.031.A3; archive hash
   locked and validated by preflight.
   Evidence: [firmware-lock.json](firmware-lock.json),
   [INPUTS.md](INPUTS.md) (Verified).
4. **Obtainable as a full package.** Approximately 14.9 GB through a
   recorded third-party distribution page; no direct URL recorded and
   the page may require interactive download.
   Evidence: [INPUTS.md](INPUTS.md) (Verified, with that caveat).
5. **Extractable.** The project produced its entire stage tree from
   this donor: services/framework/telephony JARs, SystemUI,
   SecSettings, native libraries, SELinux policy input.
   Evidence: [INPUTS.md](INPUTS.md) significant-files table
   (Verified).
6. **The radio-abstraction gap was tractable.** Samsung's Seh radio
   path was routed onto the standard Android `IRadioMessaging` path
   of the host's Qualcomm RIL, with SMS user-verified.
   Evidence: root docs `samsung_katmanlari.md`,
   [HANDOVER.md](HANDOVER.md) (Verified).
7. **Hardware expectations were enumerable early.** Static
   VINTF/lib64 scans plus logcat service lookups produced the HAL
   inventory that structured the whole port.
   Evidence: `samsung_katmanlari.md` source list (Verified).
8. **EUX as a stable, well-defined CSC family.** The build identity
   could be fixed rather than "latest"; the project pins one exact
   package and explicitly forbids substituting the latest firmware.
   Evidence: pinned identity and substitution rule (Verified).

### 4.2 Aspects deliberately left Unknown

No project record documents the following, so they are stated as
Unknown rather than inferred:

- Whether SoC similarity was a documented selection reason for the
  S23 specifically. The docs record the host's Qualcomm stack but not
  a donor-side SoC comparison.
- Whether alternative Samsung models, variants or regions were
  evaluated and rejected, and on what criteria.
- Whether the donor's partition layout or image sizes influenced the
  choice. The size budget appears as a post-choice constraint
  (debloat), not as a selection criterion.
- Whether Knox/TEE dependency depth was assessed before the choice.
  The scope-out appears as a project decision, not a selection-time
  analysis.
- Whether the donor's security-patch level relative to the host was
  weighed.

## 5. General donor compatibility checklist

Run against any candidate donor. A "no" on a starred item is a
disqualifier; a "no" elsewhere becomes a scoped-out feature with a
recorded reason.

```text
[ ] * Donor Android version == host Android version
      (SDK + framework major)
[ ] * Donor userland ABI loadable on host (64-bit-only on both
      sides verified, not assumed)
[ ] * Full firmware package obtainable from a recorded source
[ ] * Package identity pinnable (AP/CSC or equivalent + build ID)
[ ] * Download hash-lockable (SHA-256 recorded before any use)
[ ] * All needed images extractable losslessly (metadata,
      labels, capabilities preserved) with available tooling
[ ] * Repack format supported by host kernel (e.g. EROFS),
      verified
[ ] * Size budget measured: donor userland fits host
      dynamic-partition group after realistic debloat
[ ] * VINTF: framework compatibility matrix vs device manifest
      compared; mandatory interfaces satisfiable
[ ] * HAL interface type and version enumerated for every
      binding the donor framework makes (AIDL and HIDL
      separately)
[ ] * SoC-family similarity assessed - recorded as a risk
      reducer only, never as compatibility proof
[ ] * OEM framework services inventoried; for each: kill-path
      or graceful-degradation behaviour known
[ ] * Priv-app set and privapp-permissions XMLs complete and
      consistent
[ ] * OEM security/TEE dependencies (attestation, keystore,
      pay/wallet frameworks) identified and either servable or
      explicitly scoped out
[ ] * Native libraries: ELF deps, required host symbols,
      device-name and path assumptions mapped
[ ] * SELinux policy coupling understood; enforcement stays on
      as design goal
[ ] * Init/boot expectations (properties, rc services, boot
      markers) enumerable from donor trees
[ ] * Every unresolved item recorded as Unknown with an owner -
      nothing left implicitly assumed
```

## 6. Anti-patterns

- **"Same SoC family, so it will work."** OEM HAL, TEE and
  vendor-native layers sit above the SoC.
  Evidence here: zero `vendor.samsung.*` HALs on a Qualcomm-based
  host (Verified).
- **Substituting the "latest" donor firmware.** Breaks
  reproducibility; patches assert against pinned inputs.
  Evidence here: the substitution rule
  ([AI_HANDOVER.md](AI_HANDOVER.md), Verified).
- **Trusting a download page's file name.** Page name does not prove
  byte equality.
  Evidence here: the hash-lock rule in [INPUTS.md](INPUTS.md)
  (Verified).
- **Reading a service name or an empty init state as HAL proof.**
  Registration or absence alone does not verify protocol or cause.
  Evidence here: documented caveats in
  `onyx-s23-uyum-2026-12-15.md` (Verified).
- **Choosing a donor before measuring the size budget.** The
  mismatch surfaces only at repack time.
  Evidence here: the 24,514,560-byte debloat became mandatory
  (Verified).

## 7. Related documents

- [INPUTS.md](INPUTS.md) - pinned archives, hashes, stage inputs
- [firmware-lock.json](firmware-lock.json) - donor and base
  identities
- [OVERVIEW.md](OVERVIEW.md) - port architecture and build flow
- [HANDOVER.md](HANDOVER.md) - verified fixes and their boundaries
- Repository root docs: `samsung_katmanlari.md`,
  `02-yol-haritasi.md`, `onyx-s23-uyum-2026-12-15.md` - the
  underlying evidence records
