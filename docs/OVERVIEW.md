# Project overview: what it is, what it needs, how it works

This page answers the four questions a newcomer has: what is this project,
what is required, how does it work, and what is the logic behind it. Read
this first, then follow [AI_HANDOVER.md](AI_HANDOVER.md) or
[REBUILD_ROADMAP.md](REBUILD_ROADMAP.md) for deeper detail.

## What this project is

**OneUI-for-onyx** ports Samsung's One UI 8 (Android 16) onto the
**POCO F7 Global (onyx)** by grafting the Samsung userland onto an existing
custom Android: **Infinity X 3.12**. The Infinity X kernel, vendor, boot
chain, recovery and modem/RIL stay untouched. Only the three user
partitions (`system`, `system_ext`, `product`) are replaced with adapted
Samsung content, plus a small set of matching client libraries and
properties.

The project is a **development project**: it shares source patches,
diagnostics and validation notes so other developers can reproduce the
findings and continue the work. It is not a flashable daily-driver release.

## What is required

| Requirement | Detail |
| --- | --- |
| Device | POCO F7 Global (onyx) with an **unlocked bootloader** |
| Working base | **Infinity X 3.12** (Android 16, onyx) installed and booting |
| Root | KernelSU patched into `init_boot` (needed for backup and runtime trials) |
| Firmware 1 | Infinity X 3.12 onyx full OTA (pinned: 22.08.2026 GAPPS build) |
| Firmware 2 | Samsung Galaxy S23 SM-S911B, EUX, S911BXXS9EZCI (One UI 8 donor) |
| Host | Linux or WSL2, ~100 GB free, 16 GB RAM, Java 21, Android SDK/NDK, erofs-utils, smali 2.5.2 |
| Do not need | AOSP full-tree build; no kernel compilation; no proprietary blobs from this repo |

Both firmware archives are pinned by name and SHA-256 in
[firmware-lock.json](firmware-lock.json) — never substitute a "latest"
build for the pinned donor identities.

## How it works (the logic)

The device is a two-world system: the **Infinity X host** provides
everything hardware-specific, and the **Samsung guest userland** provides
the interface. The port's logic is to translate at the boundary between
them — one adaptation per layer, each with a verified reason.

```mermaid
flowchart LR
    subgraph HOST["Infinity X host (unchanged)"]
        K["Kernel + boot chain"] --- V["Vendor / ODM"]
        V --- M["Modem / RIL"] --- R["Recovery"]
    end
    subgraph GUEST["Samsung One UI guest userland (ported)"]
        F["framework.jar"]
        S["services.jar (26-step patch chain)"]
        SU["SystemUI + SecSettings"]
        A["Samsung audio clients"]
    end
    B{"Boundary translation"}
    HOST == "same kernel, HALs, SELinux enforcing" ==> B
    B ==> GUEST
    B -. "hwc backlight prop · audio HAL client libs · radio.sim path · input name map" .-> B
```

Every adaptation is driven by a **recorded failure**, not by guesswork:
for example, Samsung's `services.jar` calls Samsung-only services that do
not exist on Infinity X, so each call site that would kill `system_server`
is patched to fail gracefully or to use the host's equivalent — 26
documented steps in `xmos/patch_services.py`.

## Build and install flow

```mermaid
flowchart TD
    DL["Download pinned firmware<br/>(Infinity X OTA + Samsung S23)"] --> HV["Verify SHA-256<br/>(firmware-lock.json)"]
    HV --> EX["Extract images<br/>(oneui_extract.py / payload_extract.py)"]
    EX --> UN["Unpack EROFS with metadata<br/>(unpack.sh, meta_check.py)"]
    UN --> ST["Stage inputs<br/>(stage_from_infinity.py)"]
    ST --> PA["Patch smali/ELF<br/>(xmos/patch_*.py, assert on unknown input)"]
    PA --> BK["Bake staged inputs<br/>(rom_bake.sh)"]
    BK --> RP["Package EROFS images<br/>(repack_all.sh + image_output.sh)"]
    RP --> CK["fsck.erofs + size budget<br/>+ SHA256SUMS"]
    CK --> FL["Flash via fastbootd, slot _b<br/>(FLASHING.md, boot chain untouched)"]
    FL --> TV["Device validation<br/>(TEST_MATRIX.md)"]
    FL -. rollback .-> RB["Restore Infinity X backups"]
```

## Runtime on the device

```mermaid
flowchart LR
    subgraph P["Device partitions"]
        direction LR
        P1["boot · init_boot (KernelSU)<br/>recovery · vendor · odm<br/>modem — Infinity X, untouched"]
        P2["system · system_ext · product<br/>One UI guest, ported"]
        P3["/data — freshly formatted"]
    end
    MOD["Optional KernelSU support module<br/>(runtime fixes until baked into images)"]
    MOD -. "applies/verifies fixes" .-> P2
```

## What is not automatic yet

The full clean rebuild still has missing generators (see
[REPRODUCIBILITY_GAPS.md](REPRODUCIBILITY_GAPS.md) and
[SERVICES_CHAIN_RECOVERY.md](SERVICES_CHAIN_RECOVERY.md)). A naive bake
from the two firmwares produces an incomplete candidate that must not be
booted. The ordered path to a bootable candidate is in
[REBUILD_ROADMAP.md](REBUILD_ROADMAP.md).
