# Guidance for AI-assisted development

Read README.md, docs/OVERVIEW.md, docs/AI_HANDOVER.md, docs/INPUTS.md and
docs/REPRODUCIBILITY_GAPS.md before planning a build.

## Project identity and vision

This is a POCO F7 Global (onyx) One UI 8 port using Infinity X 3.12
Android 16. Its wider purpose is a documented, generalized OEM porting
methodology: see docs/OVERVIEW.md, docs/PORTING_METHODOLOGY.md and
docs/PORTING_OTHER_OEMS.md. Verified results, theory, failed experiments
and open gaps are deliberately kept separate; preserve that separation in
everything you write. Use the exact development donor identities in
docs/firmware-lock.json. Do not substitute the latest firmware or a
different S23 variant.

## Documentation authority map

When documents conflict, trust in this order: source code and manifests >
firmware-lock.json / reference manifests > TEST_MATRIX / KNOWN_ISSUES >
HANDOVER / OVERVIEW > methodology and guide documents. Every factual
claim in new documentation should carry an evidence category (verified on
physical device, verified from source code, documented historical result,
theoretical, unknown, not tested). Do not upgrade an evidence category
without new evidence.

## Working rules

- Work offline by default. Device operations require the current owner's
  authorization and must remain within its scope.
- Do not lock a bootloader or change boot-chain, firmware or recovery components
  as part of these patch experiments.
- Do not read, modify or publish personal storage, credentials, signing keys,
  device identifiers or private logs.
- Do not distribute proprietary donor binaries under this repository's license.
- Experimental modules are separate trials. Do not enable them all together.
- Keep exact input hashes, original files, rollback behavior and metadata.
- Treat a failed patch assertion as an unsupported input that needs investigation.
- Preserve SELinux enforcement and original permission checks.
- Record unresolved issues. Do not call syntax checks or filesystem integrity
  checks a successful boot or daily-driver validation.
- Create each output set in a fresh timestamped directory. Keep .incomplete until
  the set is complete and verified.
- Update the relevant documentation and SOURCE_MANIFEST.json with source changes.

## Local validation

Run the developer-tool tests and syntax checks described in the workflow.
The preflight tools are read-only and do not contact a phone.

Full clean reproduction remains incomplete. Missing generators are development
tasks, not files an AI should invent or replace with unrelated binaries.
