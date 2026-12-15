# Developer documentation

Detailed handover documents are available in English. The original Turkish
versions are kept in the same directory with a `_TR` suffix; commands, manifests
and source paths are identical in both languages.

| Document | Purpose |
| --- | --- |
| [OVERVIEW.md](OVERVIEW.md) | Visual project overview: what it is, what it needs, how it works (Mermaid diagrams) |
| [AI_HANDOVER.md](AI_HANDOVER.md) | AI-assisted continuation and exact donor identities |
| [firmware-lock.json](firmware-lock.json) | Original firmware archive names, metadata, download entry points and SHA-256 hashes |
| [GETTING_STARTED.md](GETTING_STARTED.md) | Clone, host requirements, Linux/WSL, SDK/NDK and smali setup (TR: [GETTING_STARTED_TR.md](GETTING_STARTED_TR.md)) |
| [INPUTS.md](INPUTS.md) | Download entry points, donor identities, exact filenames and file provenance (TR: [INPUTS_TR.md](INPUTS_TR.md)) |
| [BUILD_PIPELINE.md](BUILD_PIPELINE.md) | Extraction, metadata, patching, packaging and verification (TR: [BUILD_PIPELINE_TR.md](BUILD_PIPELINE_TR.md)) |
| [REBUILD_ROADMAP.md](REBUILD_ROADMAP.md) | Ordered path from the two firmware archives to a bootable candidate, and what still blocks it |
| [FLASHING.md](FLASHING.md) | Installing a candidate on the device and returning to the stock base |
| [HANDOVER.md](HANDOVER.md) | Architecture and exact tested state (TR: [HANDOVER_TR.md](HANDOVER_TR.md)) |
| [REPRODUCIBILITY_GAPS.md](REPRODUCIBILITY_GAPS.md) | Missing generators and work needed for a clean full rebuild (TR: [REPRODUCIBILITY_GAPS_TR.md](REPRODUCIBILITY_GAPS_TR.md)) |
| [SERVICES_CHAIN_RECOVERY.md](SERVICES_CHAIN_RECOVERY.md) | Reverse-engineering status and punch list for the services.jar chain |
| [QESD.md](QESD.md) | QESD experiments, limitations and production work (TR: [QESD_TR.md](QESD_TR.md)) |
| [TEST_MATRIX.md](TEST_MATRIX.md) | Device acceptance and issue-report requirements (TR: [TEST_MATRIX_TR.md](TEST_MATRIX_TR.md)) |
| [TROUBLESHOOTING.md](TROUBLESHOOTING.md) | Diagnosing common environment and port failures (TR: [TROUBLESHOOTING_TR.md](TROUBLESHOOTING_TR.md)) |
| [BAKE_INPUTS.md](BAKE_INPUTS.md) | Every direct staged input declared by the public bake recipe |
| [reference-inputs.json](reference-inputs.json) | Nine observed reference image/artifact checksums |
| [reference-stage-manifest.json](reference-stage-manifest.json) | Historical 212-file stage inventory |

## Start without a phone

```sh
git clone https://github.com/furkan-karapinar/OneUI-for-onyx.git
cd OneUI-for-onyx
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python tools/download_smali.py
python tools/preflight.py tools
```

Read the host package and Android SDK sections before expecting preflight to pass.
These commands do not set up every required Linux package or download firmware.

## Direct donor staging

```sh
python tools/stage_from_infinity.py --system /path/to/extracted-system --system-ext /path/to/extracted-system-ext --product /path/to/extracted-product --stage local/stage
```

This prints the 15-file copy plan. Add --write after reviewing the paths.
Existing differing files are not overwritten. Patched native libraries and
modified APKs remain separate build tasks.

## Reproduction status

The public source snapshot supports inspection and focused development.
A clean, end-to-end build still has missing generators. Pinned firmware
identities, archive hashes and download entry points are now recorded in
firmware-lock.json. The Samsung provider can require interactive downloading. The manifests make those gaps auditable rather than
silently accepting a different donor.

Do not represent this repository as a one-command reproducible or validated
daily-driver ROM until those gaps and device tests are completed.
