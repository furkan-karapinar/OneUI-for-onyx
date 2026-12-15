# Developer documentation

The detailed handover is currently written in Turkish. Commands, manifests and
source paths are shared across both language entry points.

| Document | Purpose |
| --- | --- |
| [AI_HANDOVER.md](AI_HANDOVER.md) | AI-assisted continuation and exact donor identities |
| [firmware-lock.json](firmware-lock.json) | Original firmware archive names, metadata, download entry points and SHA-256 hashes |
| [GETTING_STARTED_TR.md](GETTING_STARTED_TR.md) | Clone, host requirements, Linux/WSL, SDK/NDK and smali setup |
| [INPUTS_TR.md](INPUTS_TR.md) | Download entry points, donor identities, exact filenames and file provenance |
| [BUILD_PIPELINE_TR.md](BUILD_PIPELINE_TR.md) | Extraction, metadata, patching, packaging and verification |
| [HANDOVER_TR.md](HANDOVER_TR.md) | Architecture and exact tested state |
| [REPRODUCIBILITY_GAPS_TR.md](REPRODUCIBILITY_GAPS_TR.md) | Missing generators and work needed for a clean full rebuild |
| [QESD_TR.md](QESD_TR.md) | QESD experiments, limitations and production work |
| [TEST_MATRIX_TR.md](TEST_MATRIX_TR.md) | Device acceptance and issue-report requirements |
| [TROUBLESHOOTING_TR.md](TROUBLESHOOTING_TR.md) | Diagnosing common environment and port failures |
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
