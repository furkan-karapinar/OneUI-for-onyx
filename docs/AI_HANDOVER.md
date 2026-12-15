# Resume this project with an AI assistant

Clone the repository and open that directory as the assistant's workspace.
AGENTS.md supplies the initial project rules.

```sh
git clone https://github.com/furkan-karapinar/OneUI-for-onyx.git
cd OneUI-for-onyx
```

## Suggested first request

```text
Read AGENTS.md, docs/OVERVIEW.md, docs/AI_HANDOVER.md,
docs/firmware-lock.json, docs/HANDOVER.md and
docs/REPRODUCIBILITY_GAPS.md.
Inspect the source before making changes.
Run the read-only preflight and developer-tool tests.
List which pinned inputs I have and which generators are still missing.
Work on one reproducible fix at a time.
Do not access a phone or change firmware without my explicit authorization.
```

## Exact starting inputs

| Role | Pinned input |
| --- | --- |
| Target hardware | POCO F7 Global, onyx |
| Device/vendor foundation | Infinity X 3.12, Android 16, OFFICIAL GAPPS, 22 August 2026 |
| Base archive | Project_Infinity-X-3.12-onyx-22.08.2026-GAPPS-OFFICIAL.zip |
| Samsung donor | Galaxy S23 SM-S911B, One UI 8, Android 16 |
| Samsung region | EUX, European Union package |
| Samsung AP/PDA | S911BXXS9EZCI |
| Samsung CSC package | S911BOXM9EZCI, OXM family |
| Samsung archive | SAMFW.COM_SM-S911B_EUX_S911BXXS9EZCI_fac.zip |

Do not interpret "latest Android 16" as a moving version constraint.
The archive, date and hashes identify the actual development baseline.
The project's build-property copy identifies the Infinity base as
BP4A.251205.006, incremental 1787418908, security patch 2026-08-01.

See firmware-lock.json for archive checksums and the verified download entry
points. A matching archive filename alone does not prove identical content.

## What an AI can resume immediately

- Inspect targeted framework and ELF patch source.
- Reproduce the developer-tool tests and metadata checks.
- Verify downloaded donor archives and extracted-image hashes.
- Stage the directly extractable Infinity X inputs.
- Work on individual generators, overlays or module improvements.
- Continue the documented open issues with an explicit test plan.

## What cloning alone cannot restore

The repository excludes firmware blobs, private logs, device state and keys.
Some historical native/APK generators are still missing.
The running phone's SettingsProvider values, app permissions and root module
state are not restored by cloning Git.
An AI must not claim that all historical outputs can already be rebuilt.

## Navigation

- docs/OVERVIEW.md is the visual project overview.
- docs/GETTING_STARTED.md covers host software.
- docs/INPUTS.md identifies donor files and paths.
- docs/BUILD_PIPELINE.md describes local image work.
- docs/REBUILD_ROADMAP.md orders the path to a bootable candidate.
- docs/FLASHING.md records device installation and rollback.
- docs/HANDOVER.md records architecture and tested behavior.
- docs/SERVICES_CHAIN_RECOVERY.md tracks the services.jar punch list.
- docs/QESD.md records the incomplete QESD experiment.
- docs/TEST_MATRIX.md separates passed tests from validation gaps.
- docs/REPRODUCIBILITY_GAPS.md lists the remaining generators.
- docs/PORTING_METHODOLOGY.md and docs/PORTING_OTHER_OEMS.md are the
  generalized-method documents; distinguish their theory from this
  project's verified path.
- docs/DEVELOPMENT_HISTORY.md and docs/FAILED_EXPERIMENTS.md preserve
  the project's experience; do not re-derive closed findings.

Automatic brightness and lock/fingerprint testing were deferred by the owner.
Manual brightness, AOD and wake were verified. QESD is excluded from the
candidate. The full new image set has not been boot-validated.
