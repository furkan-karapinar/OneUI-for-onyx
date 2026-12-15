# Open work blocking a full reproduction

This file exists so that nothing stays hidden. A new developer who only
clones the repository and downloads the two firmwares still cannot
reproduce the exact final state of the test phone. Update the status of
each item below as the work is completed.

| Task | Required deliverable |
| --- | --- |
| Donor archives | Identities and archive hashes are now present in firmware-lock.json. Newly downloaded files must be verified against these hashes. There is no unattended direct ZIP URL for Samsung. |
| Final services chain | The 26-step chain (`xmos/patch_services.py`), the knox patcher and the companion patchers are published. A reverse-engineering pass over the preserved stock and final jars classified the residual historical edits into a punch list in [SERVICES_CHAIN_RECOVERY.md](SERVICES_CHAIN_RECOVERY.md). Remaining work: scripted recovery of the listed files, then a verified stock-to-final chain run. |
| ixaudio runner | Launch helper code and build command |
| Audio client SO set | Original source of each SO, patch method, and matching hash set |
| SecSettings | Source of smali/resource changes, APK packaging, and required signature-block operations |
| SystemUI | Reproducible patcher for the flashlight level mapping |
| InputReader | Source patcher for the onyx device name mapping |
| SurfaceFlinger | Complete native patcher and input checks |
| SELinux | Source policy and final CIL merge recipe |
| Overlays | Cross-platform build commands for the IMS, NFC, and power RROs |
| DT2W | Automated task that produces the APK from sources |
| Vendor packaging | Generic script that preserves metadata and adds the audio XML and backlight property |
| Support module | Boot with a fresh candidate on its own and rollback verification |
| Safe defaults | Release profile for the encryption, lock, authentication, and network debugging decisions |

## When a generator is completed

For the output of each task, add the following.

- The stock input's model/build information and SHA-256.
- The required tool versions.
- A command or script that writes only to project paths.
- Output hash and metadata verification.
- Checks that stop safely on unsupported input.
- On which device and with which functions it was verified.
- How to restore the original file and the previous working state.

Reporting success by swapping a known hash with the hash of another file
does not complete the missing generator.

## Scope of the hash manifests

reference-stage-manifest.json is a historical content inventory.
SOURCE_MANIFEST.json is the content inventory of the published source
files. A SHA256SUMS file of an image set shows the output integrity of
that candidate. These three files answer different questions.

When local sources change, SOURCE_MANIFEST.json must be refreshed.
Open a separate input manifest for new donor or patch output. Do not
silently modify the old reference manifest to fit a new attempt.
