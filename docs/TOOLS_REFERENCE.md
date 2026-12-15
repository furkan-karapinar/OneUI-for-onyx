# Tools reference

This document inventories every significant tool and script in the public
repository. For each entry it records the purpose, inputs, outputs,
external dependencies, real CLI usage, error behavior, rerun safety,
firmware identity constraints, what the tool modifies, known limitations,
and how its result can be verified.

Everything here is read from the code in this repository. Commands shown
under "Example" are copied from the repository's own documents
(BUILD_PIPELINE.md, GETTING_STARTED.md) where one exists; otherwise the
command is derived directly from the script's own argument parsing.

Shared conventions:

* Python tools target Python 3.10+ (`requirements.txt` pins
  `lz4==4.4.5` and `pyelftools==0.33`).
* Smali patchers shell out to `java -jar baksmali-2.5.2.jar` /
  `smali-2.5.2.jar` (downloaded with `tools/download_smali.py`) and give a
  single Java process a 6 GB heap (`-Xmx6g`). They assemble/disassemble
  with API level `-a 29` by design; do not change this constant in bulk.
* Native patchers assume ARM64 ELF with BTI landing pads (`bti c`,
  `0xD503245F`) as the first instruction of every hooked function.
* "FATAL:" messages, failed `assert`, and `parser.error` are fail-fast
  guards: the input did not match the tested binary layout. Treat them as
  unsupported input that needs investigation, not as a bug to patch away.

Supported firmware identities (also see docs/firmware-lock.json):

* Donor: Samsung Galaxy S23 (SM-S911B) One UI 8, build S911BXXS9EZCI
  (framework.jar, services.jar, telephony-common.jar, native libs).
* Host: POCO F7 Global (onyx), Infinity X 3.12 Android 16
  (vendor, audioserver, init, keystore2, vold, SELinux policy).

-----------------------------------------------------------------------

## 1. Extraction tools

### xmos/oneui_extract.py

* Purpose: pull `system`, `system_ext` and `product` partition images out
  of a Samsung firmware package without unpacking it to disk. It streams
  zip -> AP tar -> super.img.lz4 -> lz4 -> Android sparse -> LP metadata
  and writes only the requested partitions.
* Inputs: first argument is one of the firmware zip, the `AP_*.tar.md5`,
  `super.img.lz4`, or `super.img` (sparse or raw). The pure-Python
  implementation reads the LP geometry from the first MiB of the stream.
* Outputs: `<outdir>/<partition>.img` per requested partition, plus a
  console line per image with its size, detected filesystem kind
  (`erofs` / `ext4` / `UNKNOWN`) and, with `--sha`, its SHA-256.
* Dependencies: Python `lz4` module. No other tool.
* CLI (sys.argv, no argparse): `python -I oneui_extract.py <input>
  <outdir> [system system_ext product] [--sha]`. Flag-like arguments are
  ignored; default partitions are `system system_ext product`.
* Example (BUILD_PIPELINE.md):

  ```sh
  . .venv/bin/activate
  python xmos/oneui_extract.py local/downloads/samsung-firmware.zip \
      local/extracted-samsung system system_ext product --sha
  ```

* Error behavior: `sys.exit` when the zip does not hold exactly one
  `AP_*.tar.md5`, when the AP tar has no `super.img(.lz4)`, on an unknown
  sparse chunk type, when the requested partition is absent or empty in
  slot 0, when no LP metadata is parsed, and when an output has neither
  an erofs nor an ext4 superblock ("extraction is wrong").
* Rerun safety: idempotent as a whole; it overwrites only its own output
  files and creates `<outdir>` if missing.
* Modifies: nothing except newly written output images.
* Limitations: only dynamic partitions of slot 0; the extraction targets
  system/system_ext/product only. The patchers were written for specific
  builds and binary layouts; a hash mismatch means a porting task, not a
  bypass.
* Verification: the per-image filesystem-kind line plus `--sha` against
  the hash record you build (`local/samsung-images.sha256`).

### tools/payload_extract.py

* Purpose: minimal `payload.bin` extractor for a single partition of a
  full OTA (Infinity X onyx full OTA).
* Inputs: an OTA zip or a bare `payload.bin` file, plus a partition name.
* Outputs: one raw image file.
* Dependencies: Python standard library only (struct, zipfile, bz2, lzma).
* CLI (sys.argv, no argparse): `payload_extract.py <payload.bin|ota.zip>
  <partition> <out.img>`.
* Example (BUILD_PIPELINE.md):

  ```sh
  python tools/payload_extract.py local/downloads/infinityx-onyx-full-ota.zip \
      system local/inputs/infinity-system.img
  ```

* Error behavior: `assert hdr[:4] == b"CrAU"` on a non-payload input;
  `SystemExit("unsupported op ...")` for operations beyond REPLACE,
  REPLACE_BZ, REPLACE_XZ and ZERO (i.e. incremental/delta OTAs);
  `SystemExit("partition not found: ...")`.
* Rerun safety: idempotent for the same input; truncates/overwrites the
  output file.
* Modifies: only the output image.
* Limitations: full OTA only, one partition per run; not a general
  extractor for incremental OTAs. The output may be ext-family rather
  than EROFS (see BUILD_PIPELINE.md section B) — check with `file`
  before feeding it to unpack.sh.
* Verification: record SHA-256 of the outputs
  (`local/infinity-images.sha256`).

-----------------------------------------------------------------------

## 2. Unpack, staging and environment tools

### tools/unpack.sh

* Purpose: extract an EROFS partition image to a Linux tree and generate
  the `fs_config` / `file_contexts` metadata files that later repacking
  needs.
* Inputs: `<system|product|system_ext>` and optionally the source image
  path (default `$ONEUI_INPUT_DIR/<name>.img` under the repo's
  `work-in`).
* Outputs: `$ONEUI_WORK/<name>` (the extracted tree) and
  `$ONEUI_WORK/meta/<name>_fs_config` + `<name>_file_contexts`
  (generated by an embedded Python program using `getfattr` for
  `security.selinux` and `security.capability`).
* Dependencies: root (it re-execs itself through `sudo
  --preserve-env=ONEUI_WORK,ONEUI_INPUT_DIR`), `fsck.erofs` (must support
  `--preserve` and `--xattrs`, checked against its help output),
  `python3`, `getfattr` (attr package).
* CLI: `bash tools/unpack.sh <system|product|system_ext> [kaynak.img]`.
  Environment: `ONEUI_WORK` (required concept; default
  `$HOME/oneui-work`; must be absolute and not under `/mnt/*`),
  `ONEUI_INPUT_DIR`.
* Example (BUILD_PIPELINE.md):

  ```sh
  export ONEUI_WORK="$HOME/oneui-work"
  sudo env ONEUI_WORK="$ONEUI_WORK" bash tools/unpack.sh system \
      "$PWD/local/inputs/samsung-system.img"
  ```

* Error behavior: exits 2 on wrong argument count or invalid image name;
  exits 1 when `ONEUI_WORK` is under `/mnt/*` or relative, when sudo/root
  is unavailable, when fsck.erofs/python3/getfattr are missing, when the
  source image does not exist, and when the local fsck.erofs lacks the
  `--preserve` or `--xattrs` options.
* Rerun safety: removes and recreates the per-partition extraction
  directory (`rm -rf "$extract_dir"`) — do not point `ONEUI_WORK` at any
  folder you cannot lose. Metadata files are rewritten in full.
* Modifies: creates a root-owned tree and metadata files under
  `ONEUI_WORK`; reads only the source image.
* Limitations: xattr preservation can still fail at setxattr stage
  (EOPNOTSUPP was observed in this project even when `--xattrs` appears
  in help) — verify labels and capabilities on a sample with
  meta_check.py. ext-family inputs must not be fed here as EROFS.
* Verification: `tools/meta_check.py` and on-disk xattr inspection.

### tools/meta_check.py

* Purpose: validate the metadata produced by unpack.sh (and the tree
  behind it) before an EROFS image is built.
* Inputs: metadata directory, partition name, optional `--root` tree.
* Outputs: console report; exit code 0/1.
* Dependencies: Python standard library.
* CLI (argparse): `meta_check.py <meta_dir> <name> [--root <tree>]`.
  `name` must match `[A-Za-z0-9_-]+`. Reads
  `<meta_dir>/<name>_fs_config` and `<name>_file_contexts`.
* Example (BUILD_PIPELINE.md):

  ```sh
  sudo python tools/meta_check.py "$ONEUI_WORK/meta" system \
      --root "$ONEUI_WORK/system"
  ```

* Error behavior: per-line validation (path layout per partition kind,
  numeric uid/gid, octal mode, optional `capabilities=0x...`, SELinux
  context format, `^...$` regex that must compile). Collects at most 20
  errors, detects duplicate and missing fs_config paths when `--root` is
  given, prints errors to stderr, returns 1.
* Rerun safety: fully read-only.
* Modifies: nothing.
* Limitations: syntax/consistency check only — it cannot prove that
  xattrs survived; it cannot check uid/gid/mode against the tree (only
  path coverage).
* Verification: itself; used by repack.sh (unless `ONEUI_FAST=1`).

### tools/stage_from_infinity.py

* Purpose: copy the Infinity X donor files that can be taken directly
  (keystore2, secilc, vold, vdc, USB init rc files, IMS APK/JARs,
  qti-telephony JARs and permissions XMLs) into a local stage directory
  with hash records.
* Inputs: donor trees `--system`, `--system-ext`, `--product` (an
  extracted system tree whose root is `system/` is auto-detected via
  `bin/keystore2`).
* Outputs: `<stage>/{keystore2,secilc,vold,vdc}_infinityx`,
  `<stage>/{init.usb,init.usb.configfs}.rc_infinityx`,
  `host/system_ext/...`, `host/product/...` and, with `--write`,
  `infinity-copy-record.json` (source group, path, SHA-256 per file).
* Dependencies: Python standard library.
* CLI (argparse): `--system PATH --system-ext PATH --product PATH
  --stage PATH [--write]`. Without `--write` it only prints the plan.
* Error behavior: `SystemExit` when a donor input is missing, when a
  symlink escapes the donor tree, and when an existing stage file differs
  from the donor ("Refusing to overwrite differing stage file").
* Rerun safety: idempotent — verified in the developer tests; identical
  files are kept, differing ones stop the run.
* Modifies: only the stage directory.
* Limitations: covers only the directly extractable inputs; patched and
  generated stage files must come from other tools.
* Verification: `tests/test_developer_tools.py::StagingTests`.

### tools/download_smali.py

* Purpose: download the pinned upstream smali/baksmali 2.5.2 JARs from
  the JesusFreke Bitbucket release area. Does not download firmware.
* Inputs: none (network access).
* Outputs: `smali-2.5.2.jar`, `baksmali-2.5.2.jar` and
  `download-record.json` (file, URL, observed SHA-256) in the destination.
* Dependencies: Python standard library (urllib).
* CLI (argparse): `[--destination PATH]` (default `~/tools/smali`).
* Example (GETTING_STARTED.md):

  ```sh
  python tools/download_smali.py
  export SMALI_DIR="$HOME/tools/smali"
  java -jar "$SMALI_DIR/smali-2.5.2.jar" --version
  ```

* Error behavior: refuses downloads larger than 32 MB, rejects a
  response that is not a JAR (PK header), raises FileExistsError if a
  target appears mid-download; never overwrites an existing JAR.
* Rerun safety: idempotent — existing JARs are retained and only re-hashed.
* Modifies: only the destination directory.
* Limitations: the stored SHA-256 values are a local observation, not an
  upstream-signed attestation (the tool prints this itself).
* Verification: the record file; `preflight.py tools` checks that both
  JARs exist under `SMALI_DIR`.

### tools/preflight.py

* Purpose: read-only environment and reference-input checks. Never
  contacts a phone.
* Inputs: `docs/reference-stage-manifest.json`, `docs/reference-
  inputs.json`, `docs/firmware-lock.json` depending on the check; the
  system environment for the `tools` check.
* Outputs: console report; exit code 0 (PASS) or 1 (INCOMPLETE).
* Dependencies: Python standard library; for the `tools` check, presence
  of bash, java, git, mkfs.erofs, fsck.erofs, getfattr, setfattr, the
  `lz4` and `elftools` modules and both pinned smali JARs.
* CLI (argparse): `preflight.py <tools|inputs|stage|archives> [--root
  PATH] [--stage PATH]`. `stage` requires `--stage`.
* Examples (GETTING_STARTED.md / BUILD_PIPELINE.md):

  ```sh
  python tools/preflight.py tools
  python tools/preflight.py stage --stage local/stage
  ```

* Error behavior: lists every finding (missing tool, missing file, "HASH
  MISMATCH") and exits 1 on any failure; `p.error` when `--stage` is
  missing for the stage check.
* Rerun safety: fully read-only.
* Modifies: nothing.
* Limitations: `tools` needs a Linux-like environment for the image
  tools (it prints a note on non-Linux platforms). The stage check
  compares against the historical inventory: a newly produced patch not
  matching an old hash is expected — create a separate manifest instead
  of editing the old one.
* Verification: itself; `tests/test_developer_tools.py` covers the
  inputs and archives paths with synthetic roots.

### tools/setup_wsl.sh

* Purpose: convenience reminder/installer for the three WSL Ubuntu
  packages the pipeline relies on (erofs-utils, attr, python3).
* Inputs: none.
* Outputs: none (apt install when `--install` is passed).
* CLI: `setup_wsl.sh [--install]`; without `--install` it only lists the
  packages and exits 0.
* Error behavior: plain `apt-get`/`sudo apt-get` failure propagation
  (`set -euo pipefail`).
* Rerun safety: idempotent (apt install is a no-op when installed).
* Verification: `preflight.py tools` reports the tools afterwards.

-----------------------------------------------------------------------

## 3. DEX inspection and smali patchers (xmos/)

All of these shell out to baksmali/smali 2.5.2 (see section 2), rewrite
smali trees in place in a work directory, and reassemble into a new JAR.
They never modify the input file. `patch_services.py`,
`patch_framework.py`, `patch_semims.py` and `patch_callaudio.py` honor
`SMALI_DIR` (`~/tools/smali` default). `patch_knox.py` hard-codes the
same default without the environment override. All require Java 21
(OpenJDK 21 was used in the development environment).

### xmos/dextool.py

* Purpose: minimal pure-Python dex reader/inspector for Android 16 jars
  (dex 035-041, including the 041 multi-dex container that baksmali only
  half reads). Used interactively to find classes/methods before writing
  a patch.
* Inputs: a JAR (reads all `classes*.dex` entries).
* Outputs: console listings only.
* CLI (sys.argv, four subcommands):
  `methods JAR CLASS_SUBSTR`, `dump JAR CLASS METHOD`,
  `calls JAR METHOD_SUBSTR`, `strings JAR SUBSTR`.
* Example (BUILD_PIPELINE.md):

  ```sh
  python xmos/dextool.py methods local/work/services-base.jar \
      AutomaticBrightnessController
  python xmos/dextool.py dump local/work/services-base.jar \
      'Lcom/android/server/display/AutomaticBrightnessController;' \
      onSensorChangedInternal
  ```

* Error behavior: crashes on malformed input; no validation.
* Rerun safety: read-only.
* Also used as a library: `open_jar`, `find_method`, `Dex`,
  `iter_methods` are imported by `patch_brightness_clock.py`,
  `patch_nfc_startup_trial.py`, `build_dex_trial.py`,
  `build_audio_trial.py`. `patch_services.py` imports nothing from it
  (it carves the 041 container itself).
* Verification: inspection only — no test.

### xmos/patch_services.py

* Purpose: the core system_server patcher. Bakes 26 numbered fixes into
  One UI's `services.jar` so system_server runs on a non-Samsung
  (HyperOS/Infinity X) vendor inside the container: health bridge,
  waitForService guard, SemDisplayQuality skip, camera worker wrap,
  keystore super-key refusal survival, no Weaver, lmkd protocol,
  USB gadget stubs, boot-completed property rename, user-data destroy
  guards, SP protector, dump/reason calls, CE storage protection, audio
  permission controller, Recents policy, NFC persistence, communication
  strategy fallback, receiver export flag, STREAM_MUSIC volume, BT
  codec, DT2W wake locks (full list in the module docstring and step
  comments).
* Inputs: stock `services.jar` (must be a single `classes.dex` 041
  container), a work directory, output path.
* Outputs: patched `services.jar` (`classes.dex` + `classes2.dex` when
  the container has two sub-dexes, written ZIP_STORED).
* Dependencies: java (baksmali/smali 2.5.2), 6 GB Java heap; 041
  sub-dexes are carved into standalone 039 dexes first.
* CLI (argparse): `[--skip N,N,...] <stock> <work> <out>`; step numbers
  must be in 1..26 (ArgumentTypeError otherwise). `XMOS_SKIP` accepts the
  same list and is combined with `--skip`. Six single-fix subcommands
  bypass argparse entirely (checked against `sys.argv[1]`), each with
  `(base, work, out)`: `--lmkd-only`, `--receiver-only`,
  `--volume-only`, `--dt2w-only`, `--btcodec-only`,
  `--active-stream-only`.
* Example (BUILD_PIPELINE.md):

  ```sh
  python xmos/patch_services.py --active-stream-only \
      local/work/services-base.jar local/work/active-stream \
      local/stage/services-audio.jar
  ```

* Error behavior: fail-fast throughout — `FATAL:` exits when the input
  is not the expected single-`classes.dex` container, when a smali
  anchor is missing or matches more than once, when an instruction
  layout changed, and the single-fix modes require an already-assembled
  039 base dex and distinct base/output paths.
* Rerun safety: not rerun-safe in place (work dir is rebuilt each run);
  safe as a fresh run producing a new output. The single-fix modes are
  designed to be applied to an already patched JAR.
* Firmware identity: One UI 8 S911BXXS9EZCI services.jar; anchors are
  build-specific.
* Modifies: a smali tree under `<work>` and produces the output JAR.
* Limitations: per BUILD_PIPELINE.md, historical `--skip` selections and
  the final-stage combination are a reproduction gap. `patch_lmkd` and
  friends verify exact instruction sequences; any Samsung update breaks
  them loudly.
* Verification: none automated in this repository; produce per-input
  hash records and follow TEST_MATRIX.md for device validation.

### xmos/patch_framework.py

* Purpose: compatibility patches for One UI's `framework.jar`: camera ID
  map (Samsung-only camera IDs remapped to Xiaomi IDs, overridable at
  runtime via the `xmos.camera.idmap` property), Samsung vendor camera
  characteristic fallback to standard keys, a `TelephonyBaseUtilsStub`
  needed by Qualcomm IMS, hidden-API keyword stripping for smali 2.5.2's
  broken flag output, and a rewritten `UidPackageState.writeToParcel`.
* Inputs: stock `framework.jar`, work dir, output path.
* Outputs: patched `framework.jar`.
* Dependencies: java (baksmali/smali 2.5.2), 6 GB heap.
* CLI (sys.argv, no argparse): `python -P patch_framework.py <stock
  framework.jar> <work dir> <out jar>`.
* Error behavior: `FATAL: CameraManager not found`,
  `assert ... "CameraCharacteristics.get layout changed"`, `assert
  un != n` (UidPackageState in the camera dex would need a merge),
  `sys.exit("FATAL: UidPackageState not found")`.
* Rerun safety: fresh work dir each run; safe as a new output.
* Firmware identity: S911BXXS9EZCI framework.jar; the hooked
  `getCameraCharacteristics(String,int)` /
  `openCameraDeviceUserAsync` headers include hidden-API keywords, so an
  update in flags changes the anchor.
* Modifies: smali tree and output JAR.
* Limitations: only the dex containing `CameraManager` is patched; the
  camera map default is the Xiaomi onyx topology (no telephoto).
* Verification: per-input hash record; device camera testing per
  TEST_MATRIX.md.

### xmos/patch_telephony.py

* Purpose: patch One UI's `telephony-common.jar` for a non-Samsung radio
  HAL: UiccController stops asking `ISehRadioSim` (3 "default" modem
  service switches become `xmos-aosp-radio`), SIM phonebook goes through
  the AOSP EF loader, USIM capacity is built from EF_ADN size, empty PCO
  updates are dropped, SMS-over-IMS gates switch from
  `mIsSmsOverImsOnly` to registration state, CS SMS uses AOSP
  `IRadioMessaging`, signal bars fall back to measured AOSP levels, and
  the IMS fallback package becomes `org.codeaurora.ims`.
* Inputs: stock `telephony-common.jar` (`classes.dex`), work dir, output.
* Outputs: patched `telephony-common.jar`.
* Dependencies: java (baksmali/smali 2.5.2), 6 GB heap.
* CLI (sys.argv, no argparse): `python -P patch_telephony.py <stock
  telephony-common.jar> <work> <out>`.
* Example (BUILD_PIPELINE.md):

  ```sh
  python xmos/patch_telephony.py local/work/telephony-common-stock.jar \
      local/work/telephony local/stage/telephony-common_patched.jar
  ```

* Error behavior: `FATAL:` exits for each anchor ("expected 3 Samsung
  radio switches", "loadAllFromPBEntry not found", "getUsimPBCapaInfo
  not found", "onPcoDataChanged not found", "isImsforNonLegacyImsSms
  layout changed", "ImsResolver Samsung IMS default not found", ...).
* Rerun safety: fresh work dir each run; safe as a new output.
* Firmware identity: One UI S911B telephony-common.
* Modifies: smali tree and output JAR.
* Verification: hash record; SIM/data/SMS testing on device.

### xmos/patch_callaudio.py

* Purpose: second pass over `framework_patched.jar`: translates Samsung
  Telecom's `g_call_sim_slot` / `g_call_state` audio parameters into the
  Qualcomm `vsid=..;call_state=..;call_type=UNKNOWN` form via a new
  `android.media.XmosCallAudio` helper hooked into
  `AudioManager.setParameters`.
* Inputs: an already patched framework JAR path and a work dir. Note
  this tool rewrites the JAR in place (tmp file + `os.replace`).
* Outputs: the same JAR, patched.
* Dependencies: java (baksmali/smali 2.5.2); imports
  `soften_hiddenapi`, `run`, `BAKSMALI`, `SMALI`, `API` from
  `patch_framework.py`.
* CLI (sys.argv, no argparse): `python -P patch_callaudio.py
  framework_patched.jar WORKDIR`.
* Error behavior: `FATAL: AudioManager.setParameters not found`; the
  dex is located by scanning for both the `AudioManager` descriptor and
  source-file marker.
* Rerun safety: idempotent on its own hook (the helper is re-added fresh
  from the rebuilt tree each run because the work dir is deleted).
* Firmware identity: framework that already went through
  patch_framework.py.
* Verification: hash record; call-audio test on device.

### xmos/patch_semims.py

* Purpose: second pass over `framework_patched.jar`: when
  `com.sec.imsservice` is hidden (`XMOS_HIDE_SEC_IMS=1`),
  `SemImsManager.connectService` registers a RESTART receiver without an
  export flag, which kills system_server on Android 16; the patch passes
  `RECEIVER_EXPORTED` (2) instead.
* Inputs/outputs/deps: same in-place JAR rewrite pattern as
  patch_callaudio.py; imports the same helpers from patch_framework.
* CLI (sys.argv, no argparse): `python -P patch_semims.py
  framework_patched.jar WORKDIR`.
* Error behavior: `assert b.count(old) == 1 and b.count(".registers 4")
  == 1` on the `connectService` body.
* Firmware identity: framework containing
  `Lcom/samsung/android/ims/SemImsManager;`.
* Verification: hash record; IMS boot test.

### xmos/patch_knox.py

* Purpose: answer Samsung Knox/ICCC status reads locally as "everything
  is fine": `IcccManagerService.getSecureData/getTrustedBootData` and the
  Knox Guard `getTAStateSetError` clamp in services.jar, plus the
  app-facing `IntegrityControlCheckCenter` client methods in
  framework.jar. Status flags read 0 ("Normal"); no TEE/attestation keys
  are faked and Samsung Pay hardware paths are untouched (stated in the
  docstring).
* Inputs: framework.jar and services.jar paths, work dir, two outputs.
* Outputs: patched framework and services JARs.
* Dependencies: java (baksmali/smali 2.5.2); SMALI_DIR is hard-coded to
  `~/tools/smali` (no env override).
* CLI (sys.argv, no argparse): `python -P patch_knox.py
  IN_framework.jar IN_services.jar WORKDIR OUT_framework.jar
  OUT_services.jar`.
* Error behavior: `replace_method` fails on header regex mismatch
  ("FATAL: <tag>: N header matches"); multi-byte hiddenapi flags abort
  (`FATAL: multi-byte hiddenapi flag`); after patching it re-opens both
  JARs, verifies the dex set and `testzip()`, exiting on corruption.
* Rerun safety: fresh work dir; safe as new outputs.
* Firmware identity: S911BXXS9EZCI framework + services.
* Verification: hash record; Samsung app integrity screens on device.

### xmos/patch_brightness_clock.py

* Purpose: use Android uptime for light events consumed by the
  uptime-based AutomaticBrightnessController (direct dex byte patch, no
  smali round-trip).
* Inputs: base services JAR, output path.
* Outputs: new JAR (zipfile mode `x`).
* Dependencies: imports `open_jar`, `find_method` from `dextool`;
  rewrites the dex with sha1/adler32 recomputation.
* CLI (sys.argv, no argparse): `patch_brightness_clock.py <base>
  <output>`.
* Example (BUILD_PIPELINE.md):

  ```sh
  python xmos/patch_brightness_clock.py \
      local/work/services-supported-clock-base.jar \
      local/work/services-clock.jar
  ```

* Error behavior: `SystemExit("Output already exists")` when the output
  exists; asserts on exactly one method hit, sub-dex 0 with version
  039, registers == 14, code length == 466, specific instruction
  content at pcs 33/35/37/40, and exactly one `uptimeMillis()` method id.
* Rerun safety: refuses to overwrite an existing output — rerun-safe by
  construction.
* Firmware identity: expects the already-assembled 039 dex produced by
  patch_services.py, i.e. a chained patch, not an independent stock JAR
  (BUILD_PIPELINE.md warns about this explicitly).
* Verification: none automated; hash record.

### xmos/patch_nfc_startup_trial.py

* Purpose: prepare an NFC startup experiment without disabling the boot
  rollback: disables the previously added
  `PackageInfoUtils.isXmosNfcPackage` startup override by rewriting its
  body to return false.
* Inputs: base services JAR that already contains the NFC startup
  override; new output path.
* Outputs: new JAR (zipfile mode `x`).
* Dependencies: `dextool` imports.
* CLI (argparse): `patch_nfc_startup_trial.py <base> <output>`.
* Example (BUILD_PIPELINE.md):

  ```sh
  python xmos/patch_nfc_startup_trial.py \
      local/work/services-supported-nfc-base.jar local/work/services-nfc.jar
  ```

* Error behavior: `parser.error("output must be a new path")`, "expected
  one existing NFC startup override", "NFC override layout differs from
  the tested base" (checks sub-dex 0, version 039, no try blocks,
  registers 3, ins 1, body length 2..40 and both const-strings present).
* Rerun safety: refuses to overwrite the output.
* Firmware identity: chained patch on a patched base jar.
* Verification: none automated; hash record.

### xmos/patch_qtidata.py

* Purpose: build an unsigned CneApp APK with idempotent network callback
  teardown — wraps `DataCallAgent$Tracker.destroyNetworkRequest()V`'s
  unregisterNetworkCallback call in a try/catch for
  IllegalArgumentException, strips signature entries.
* Inputs: source CneApp APK, output APK path, `--smali-dir`.
* Outputs: unsigned APK.
* Dependencies: java (baksmali/smali 2.5.2, default `~/tools/smali`).
* CLI (argparse): `<source> <output> [--smali-dir PATH]`.
* Error behavior: catches OSError/ValueError/BadZipFile/
  CalledProcessError and exits 1 with `patch_qtidata: <message>`;
  refuses identical input/output; requires exactly one DEX containing
  the Tracker descriptor and exactly one matching method layout.
* Rerun safety: overwrites the output only at the final atomic
  `candidate.replace(output)`; uses a temporary directory.
* Verification: none automated; the output is unsigned and for analysis.

### xmos/patch_ssrm_warning.py

* Purpose: suppress only the SDHMS "Fails to parse DEFAULT policy XML."
  dialog in decompiled `com.sec.android.sdhms.settings.M` smali.
* Inputs: decompiled smali source file, output path.
* Outputs: patched smali text file.
* CLI (argparse): `<source> <output>`.
* Error behavior: `parser.exit(1, ...)` when the file is not
  `com.sec.android.sdhms.settings.M`, and when the DEFAULT-policy
  warning anchor matches other than exactly once.
* Rerun safety: plain file rewrite to a new path.
* Verification: none automated.

### xmos/remap_aidl.py

* Purpose: rewrite AIDL transaction codes in Samsung's audio client
  stub libraries so a Samsung guest can talk to HyperOS/Infinity X's
  audioserver; unknown/blocked methods (strategies, volume groups,
  haptic playback) are remapped to 0xfff0 so the host answers
  UNKNOWN_TRANSACTION.
* Inputs: runs in a directory that contains `h/` (host) and `g/` (guest)
  libraries plus their `llvm-objdump -d -C <lib>.so` disassembly files
  (`<lib>.dis`); takes bare library names as arguments. `audiopolicy-
  aidl-cpp.so` additionally requires the two strategy-role transaction
  sites to be present.
* Outputs: `p_<lib>` (patched copy of the guest library).
* Dependencies: `llvm-objdump` output (pre-generated), not nm.
* CLI (sys.argv): `python remap_aidl.py LIB...`.
* Error behavior: `sys.exit('FATAL: transaction site not found ...')`
  for the strategy-role methods; asserts each patched instruction is the
  expected `mov w1, #code` encoding.
* Rerun safety: regenerates `p_<lib>` from the pristine `g/<lib>` each
  run.
* Firmware identity: guest = One UI audio AIDL stubs, host = HyperOS
  numbering (h/ + g/ dumps of the actual devices' libraries).
* Modifies: a copy of the guest ELF.
* Verification: none automated; the h/g dumps must come from the actual
  host/guest binaries.

-----------------------------------------------------------------------

## 4. Native (ELF) and SELinux patchers

### xmos/patch_ac.py

* Purpose: make Samsung's libaudioclient share AudioFlinger's control
  block layout with HyperOS: audio_track_cblk_t ramp-volume fields are
  dropped and buffers start at cblk+0xe8; `isramp`/`rampstate` are
  stubbed out behind BTI-safe landing pads; optionally nops the
  mAttributes copy so tagged attributes are accepted.
* Inputs: `IN` ELF, `OUT` path, and `key=VA` pairs where key is one of
  `track`, `record`, `isramp`, `rampstate`, `tags` and VA is the
  hexadecimal virtual address of the instruction to patch. These
  addresses come from manual disassembly — there is no symbol lookup.
* Outputs: patched ELF copy.
* Dependencies: none beyond Python (struct-based PT_LOAD walking).
* CLI (sys.argv): `python patch_ac.py IN OUT track=0x... record=0x...
  isramp=0x... rampstate=0x... [tags=0x...]` (track/record/isramp/
  rampstate are mandatory keys; `tags` optional).
* Error behavior: `assert` on the expected `add` instruction encoding
  (`(w & 0xffc00000) == 0x91000000`, immediate 0x100) and on the
  `tags` nop; crashes on malformed ELF.
* Rerun safety: regenerates OUT from the pristine input each run.
* Firmware identity: One UI libaudioclient.so addresses.
* Verification: none automated.

### xmos/patch_audioflags.py

* Purpose: patched copy of HyperOS's
  `libaudio_aidl_conversion_common_{cpp,ndk}.so` for One UI: each
  `legacy2aidl_audio_{output,input,flags}_flags_t_int32_t_mask` thunk
  gets a code cave that masks Samsung-only flag bits instead of
  rejecting the whole AudioTrack with BAD_VALUE.
* Inputs: `IN.so OUT.so NM_EXE` (nm is invoked as
  `nm -D --defined-only`).
* Outputs: patched ELF with the executable PT_LOAD size extended into
  file padding.
* Dependencies: binutils/llvm `nm` able to read ARM64 ELF.
* CLI (sys.argv): `python -P patch_audioflags.py IN.so OUT.so NM_EXE`.
* Error behavior: `assert len(syms) == len(KEEP)` when a mask symbol is
  missing; asserts the BTI+branch prologue and the cave room ("no cave
  room").
* Rerun safety: regenerates OUT each run.
* Firmware identity: HyperOS library for onyx.
* Verification: none automated.

### xmos/patch_format24.py

* Purpose: make `libaudio_aidl_conversion_common_ndk.so` report the
  Qualcomm HAL's INT_32 PCM profiles as 24-bit packed so the guest
  audioserver opens deep_buffer at 24 bits (32-bit PCM played as crackle
  or silence otherwise).
* Inputs: `IN.so OUT.so NM_EXE`; locates the single
  `aidl2legacy_AudioFormatDescription_audio_format_t` symbol.
* Outputs: patched ELF with a code-cave wrapper (`bl impl; cmp x0,#3;
  mov x0,#6` on 32-bit).
* Dependencies: `nm` (binutils/llvm).
* CLI (sys.argv): `python -P patch_format24.py IN.so OUT.so NM_EXE`.
* Error behavior: `assert len(t) == 1`; asserts the BTI prologue and
  cave room.
* Rerun safety: regenerates OUT each run.
* Verification: none automated.

### xmos/patch_edm.py

* Purpose: make Samsung's Knox MDM checks in
  `libedmnativehelper.so` answer at once (the port has no
  `edmnativehelper` service): every listed
  `EDMNativeHelper` check method is overwritten with a BTI-safe
  `bti c; mov w0,#0/1; ret` stub.
* Inputs: `in.so out.so`.
* Outputs: patched ELF copy.
* Dependencies: `pyelftools` (ELFFile, .dynsym, .text section mapping).
* CLI (sys.argv): `python patch_edm.py in.so out.so`.
* Error behavior: `sys.exit(f"not found: ...")` for any wanted method
  not found; deliberately does not null out `android::getService()`
  itself (a previous attempt crashed the guest at boot).
* Rerun safety: regenerates OUT each run.
* Verification: none automated.

### tools/patch_vibratorservice.py

* Purpose: redirect Samsung `AidlHalWrapper` Seh-extension methods of
  `libvibratorservice.so` to the base `HalWrapper` versions so a missing
  `ISehVibrator` host extension no longer crashes system_server in
  `supportsHapticEngine`.
* Inputs: `in.so out.so`.
* Outputs: patched ELF copy (BTI landing pad + branch to base impl).
* Dependencies: `nm -D --defined-only` and `llvm-objdump -d
  --no-show-raw-insn`, selected through `NM` / `LLVM_OBJDUMP`
  environment variables (defaults `nm`, `llvm-objdump`).
* CLI (sys.argv): `python tools/patch_vibratorservice.py <in.so>
  <out.so>`.
* Example (BUILD_PIPELINE.md):

  ```sh
  python tools/patch_vibratorservice.py local/work/libvibratorservice-stock.so \
      local/stage/libvibratorservice_xmos.so
  ```

* Error behavior: skips methods without a base counterpart ("skip (no
  base)") — the count printed at the end is the honest result. Per
  BUILD_PIPELINE.md, verify that these tools read ARM64 ELF and that
  BTI entries are preserved.
* Rerun safety: regenerates OUT each run.
* Verification: none automated; disassembly review.

### tools/patch_sepolicy_classes.py

* Purpose: make Samsung's `plat_sepolicy.cil` class/permission
  declarations match the onyx (Infinity X) platform's so the onyx
  vendor policy (which uses newer `nlmsg` permissions etc.) compiles
  against it; also adds the missing `policycap` statements.
* Inputs: `<samsung.cil> <onyx_classes.txt> <out.cil>` — the reference
  file is a list of `(class ...)` / `(common ...)` / `(policycap ...)`
  s-expressions extracted from the onyx policy.
* Outputs: rewritten CIL text.
* CLI (sys.argv): `patch_sepolicy_classes.py <samsung.cil>
  <onyx_classes.txt> <out.cil>`.
* Error behavior: `sys.exit("FATAL: onyx drops permissions from ...")`
  when the replacement would remove a permission.
* Rerun safety: regenerates OUT each run.
* Modifies: only the output CIL.
* Verification: consumed by rom_bake.sh (the rewritten
  plat_sepolicy.cil is baked into the system tree); policy compile
  happens on device at boot.

### xmos/patch_camfeature.py

* Purpose: rewrite One UI's `/system/cameradata/camera-feature.xml` for
  the Xiaomi sensors: each S23 picture size becomes the nearest JPEG
  size of the same aspect that the POCO F7 HAL lists and the app's
  Resolution enum knows (BACK/FRONT tables in the file).
* Inputs: stock XML path, output XML path.
* Outputs: rewritten XML text.
* CLI (sys.argv): `python -P patch_camfeature.py <stock xml> <out xml>`.
* Error behavior: none — unknown sizes are left untouched; prints the
  number of rewritten lines.
* Rerun safety: regenerates OUT each run.
* Limitations: back 4:3 tops out at 2880x2160 for now (documented in
  the source); a HAL/enum update requires re-checking the tables.
* Verification: device camera session testing.

-----------------------------------------------------------------------

## 5. Bake, repack and image-output tools

### tools/image_output.sh

* Purpose: shared output layout for image builders: creates a fresh
  `YYYY-MM-DD_HH-MM_SS_<label>` directory in Türkiye time (TRT is
  computed as UTC+3 directly, so Git Bash without tzdata works), marks
  it `.incomplete`, and on completion writes `SHA256SUMS` and removes
  the marker. Previous packages are never overwritten.
* Provided functions (sourced, not called directly):
  `oneui_new_image_dir PARENT LABEL`,
  `oneui_check_image_dir DIR`,
  `oneui_finish_image_dir DIR IMAGE...`.
* CLI: no direct CLI; source it: `source tools/image_output.sh`.
* Error behavior: rejects labels outside `^[a-zA-Z0-9][a-zA-Z0-9_-]*$`,
  gives up after 5 colliding timestamp attempts, requires an open
  `.incomplete` directory for finishing, requires each listed image to
  be a non-empty regular `*.img` file.
* Rerun safety: by design never reuses a directory.
* Verification: `sha256sum -c SHA256SUMS` in the finished directory.

### tools/ilerleme.sh

* Purpose: local build progress logger used by repack.sh (`ilog` appends
  timestamped lines, `ipct` appends percentage lines to
  `out/repack-progress.log`, path overridable via `ILOG`).
* CLI: no CLI; `source` it from other scripts.
* Rerun safety: append-only log.
* Verification: none.

### tools/rom_bake.sh

* Purpose: bake the takeover fixes into a copied build tree. Called by
  repack.sh after debloat as `rom_bake.sh <system|product|system_ext>
  <build_dir>`. Per partition it replaces/creates staged files
  (services.jar, framework.jar, audioserver launcher + ixaudio client
  libs, patched telephony-common, SecSettings, libinputreader,
  surfaceflinger, vibrator/EDM/audio-aidl libraries, plat_sepolicy.cil,
  IMS/CarrierConfig/SystemUI/QESD/Dt2w APKs, init rc files), edits
  build.prop and floating_feature.xml, injects SELinux allow rules and
  boot-stage diagnostics into init.rc, empties two Samsung audio
  legacy libs, and repairs lost `security.selinux` xattrs afterwards.
* Inputs: `$ONEUI_STAGE` (default `<repo>/out/rom/stage`) — every
  directly referenced file must exist, plus the loop-selected
  `ixaudio/hw/ix/*` group. Fail-fast on any missing stage file or tree
  path.
* Outputs: modifications inside the passed build tree only.
* Dependencies: coreutils (install, chown, setfattr), python3 (label
  repair step), awk/sed for init.rc and stage_policy.conf edits.
* CLI: internal — invoked by repack.sh via `ONEUI_BAKE`; do not call it
  manually unless you have a prepared tree.
* Error behavior: `die` on missing stage/tree files, on init.rc marker
  count mismatch, on floating_feature edit failure.
* Rerun safety: applied to a fresh copy made by repack.sh; the original
  tree stays pristine for meta_check.
* Diagnostics-only switches: `ONEUI_IXPOL` (replace SELinux files with
  Infinity X's from /root/ixpol), `ONEUI_FORCECOMPILE`,
  `ONEUI_XMLOG` (permissive xmlog logging services), `ONEUI_IXVOLD`,
  `ONEUI_SAMVOLD`, `ONEUI_IXSECILC`, `ONEUI_IXBT` (Bluetooth APEX
  experiment; must never be combined with the daily profile).
* Verification: none standalone; the images it produces are verified by
  fsck.erofs + SHA256SUMS + size_check.

### tools/repack.sh

* Purpose: build one partition image (system / product / system_ext)
  from the extracted tree plus metadata: copies the tree, applies the
  debloat list, bakes via `ONEUI_BAKE`, then runs mkfs.erofs (or ext4
  for development) and writes the image to a fresh timestamped output
  directory, followed by size_check.
* Inputs: `$ONEUI_WORK/<name>` tree and `$ONEUI_WORK/meta/*` metadata
  (from unpack.sh), optional `$ONEUI_BAKE` script, optional
  `tools/debloat/<name>.txt`.
* Outputs: `<output_dir>/<name>.img` (+ `.incomplete` / `SHA256SUMS`
  bookkeeping), a size_check run.
* Dependencies: root (sudo re-exec preserving ONEUI_* variables),
  mkfs.erofs (Ubuntu's erofs-utils lacks `--fs-config-file`; the script
  detects this and relies on on-disk xattrs instead), python3,
  optionally mke2fs/e2fsck for the ext4 path.
* CLI: `bash tools/repack.sh <system|product|system_ext>`.
  Environment: `ONEUI_WORK` (absolute, not under /mnt/*), `ONEUI_OUT`
  (default `out/rom/images`), `ONEUI_IMAGE_DIR` (reuse a set),
  `ONEUI_Z` (default `lz4hc`), `ONEUI_TIMESTAMP` (default `0`,
  numeric), `ONEUI_WORKERS` (default 6), `ONEUI_FAST` (skip the full
  tree metadata check and use lz4), `ONEUI_EXT4` (writable ext4 dev
  image), `ONEUI_BAKE`, plus the bake diagnostics.
* Example (BUILD_PIPELINE.md):

  ```sh
  sudo env ONEUI_WORK="$ONEUI_WORK" ONEUI_STAGE="$ONEUI_STAGE" \
      ONEUI_OUT="$ONEUI_OUT" ONEUI_BAKE="$ONEUI_BAKE" \
      bash tools/repack_all.sh
  ```

* Error behavior: exits 2 on usage/name/timestamp errors; exits 1 on
  missing tools/tree/metadata, missing or colliding output image, and
  invalid debloat paths (absolute, tab/CR, `..` traversal).
* Rerun safety: refuses to overwrite an existing `<name>.img` or
  `.partial`; each run makes a new temp work dir and cleans it up.
* Modifies: the output directory only (the debloat/bake steps act on a
  copy).
* Verification: size_check.py at the end; fsck.erofs and SHA256SUMS on
  the output set.

### tools/repack_all.sh

* Purpose: keep all images and their log from one invocation in one
  output directory; runs repack.sh for each partition (default order
  system_ext product system) and finishes the set.
* Inputs: same environment as repack.sh; optional positional image
  names.
* Outputs: one image directory with `<name>.img` per partition plus
  `repack.log` and `SHA256SUMS`.
* CLI: `bash tools/repack_all.sh [system|system_ext|product ...]`
  (designed to run inside WSL as root:
  `wsl -u root -e bash /mnt/d/OneUI-InfinityX/tools/repack_all.sh`).
* Error behavior: invalid/duplicate image names exit 2; a failed
  partition logs `HATA: <name> paketlenemedi` and exits 1 (the
  directory then keeps `.incomplete`).
* Rerun safety: always a new directory.
* Limitations: manages only system, product and system_ext; the vendor
  audio XML and HWC build.prop change must be prepared separately (see
  build_audio_rom_candidate.sh and BUILD_PIPELINE.md section H).
* Verification: `oneui_finish_image_dir` writes SHA256SUMS only when
  every listed image is present and non-empty.

### tools/debloat/system.txt, tools/debloat/product.txt

* Purpose: one path per line (image-root relative), removed by
  repack.sh from the copy before baking. Comments start with `#`.
  Removed per a user approval recorded in the file header (2026-12-13);
  system.txt currently lists 26 entries, product.txt 5.
* Rerun safety: read-only input.
* Verification: paths are validated (no absolute/`..` paths) and
  meta_check runs before removal, so the pre-debloat tree is checked
  first.

### tools/ayiklama.txt

* Purpose: additional removal list consumed by rom_bake.sh (format
  `<partition>/<path>`, currently 50 entries: AREmoji*, DigitalKey,
  KnoxZt..., Bixby, etc.). Separate from the debloat lists because it is
  applied during bake and therefore only to the baked copy.
* Verification: none; entries for non-existing paths are silently
  skipped.

### tools/size_check.py

* Purpose: check repacked image sizes against the fixed
  dynamic-partition budget of the old working area (LIMIT =
  8,862,752,768 bytes).
* Inputs: `$ONEUI_OUT` (default `out/`) — sums every `*.img` there.
* CLI: no arguments; `ONEUI_OUT` selects the directory. repack.sh calls
  it as `ONEUI_OUT="$output_dir" python3 tools/size_check.py`.
* Error behavior: exit 1 when the total exceeds the budget; prints
  per-image sizes, total, margin.
* Rerun safety: read-only.
* Limitations: per BUILD_PIPELINE.md, the budget is specific to the
  original working area — determine your own candidate's budget and
  image set first.
* Verification: itself.

### tools/build_audio_rom_candidate.sh

* Purpose: session-pinned reference recipe (2026-12-15), not a general
  build entry point. The recorded module-free audio candidate build of
  the project device: verifies stage/vendor/Bluetooth inputs against
  the pinned `out/rom/reconcile-2026-12-15/build-inputs.sha256`
  manifest plus two hard-coded vendor XML hashes, then produces a fresh
  timestamped image set (vendor.img via mkfs.erofs lz4hc; system.img
  via repack.sh with the diagnostics profile; reused product/system_ext
  images) and fsck-verifies all four images.
* Inputs: `$ONEUI_WORK` (default /root/oneui-work),
  `$ONEUI_VENDOR_TREE` (default /root/vendor_ix/tree),
  `out/rom/stage-reconciled`, `out/rom`, `out/rom/active-stream-test/
  primary.xml`, the pinned manifest under `out/rom/reconcile-2026-12-15`
  (these out/ artifacts are not part of the public repository).
* Outputs: a `rom-audio` image directory with system/vendor/system_ext/
  product images + SHA256SUMS.
* CLI: `bash tools/build_audio_rom_candidate.sh [OUTPUT_PARENT]`; must
  run as root on Linux (xattr preservation is checked before building).
* Error behavior: fails on wrong argument count, non-root, missing
  tools (mkfs.erofs, fsck.erofs, getfattr, sha256sum, python3), missing
  trees, lost SELinux labels, changed pinned inputs, or an invalid
  Bluetooth XML.
* Rerun safety: always a new directory; refuses to mix image sets when
  the pinned inputs changed.
* Status: per its own header, another developer's tree will normally
  stop at the pinned checks by design; read it as a working example and
  generate your own build-inputs manifest for your candidate.
* Verification: fsck.erofs per image, SHA256SUMS.

### tools/build_live_candidate.sh

* Purpose: device-side reference recipe (2026-12-15), not a general
  build entry point. The recorded on-device offline assembly run: it
  only ever builds image files under /data/local/tmp and never writes a
  block device. Verifies the onyx device identity, refuses to build
  with a warm battery, then produces lz4hc erofs images with mkfs.erofs
  plus per-partition file contexts and fsck-verifies each image.
* Inputs: `/data/local/tmp/oneui_image_build_20261215` containing
  `tree-<part>` and `<part>-full-contexts` for system, vendor, product
  (session-specific; not in the repository).
* Outputs: `images/<part>.img` + `SHA256SUMS`.
* CLI: none — it is a `#!/system/bin/sh` script recorded for that one
  session; the supported path for real builds remains a Linux build
  environment.
* Error behavior: `set -eu`; exits when the working directory, device
  identity (`getprop ro.product.vendor.device` = onyx) or battery
  temperature (<450) checks fail.
* Verification: fsck.erofs per image + SHA256SUMS.

-----------------------------------------------------------------------

## 6. Packaging, trial-build and manifest tools

### tools/package_daily_support.py

* Purpose: package the candidate support module ZIP using the
  separately built DeX helper binary.
* Inputs: helper binary path (arg 1), output ZIP path (arg 2).
* Outputs: support ZIP containing the files of `tools/oneui_daily_support`
  plus `retry/service.sh` and `retry/checksums` from
  `tools/oneui_onyx_retry` and the helper as `sec_touchpad`; .sh files
  and the helper get mode 0755.
* Dependencies: Python standard library.
* CLI (sys.argv): `python tools/package_daily_support.py
  local/stage/sec_touchpad out/oneui_daily_support.zip`.
* Example: the exact command above appears in BUILD_PIPELINE.md section
  E.
* Error behavior: `SystemExit` when the helper's SHA-256 differs from
  the tested hash (`0db200de...b04efd`) — "Helper differs from the
  tested binary. Review source and guards before updating."
* Rerun safety: refuses to overwrite (`zipfile.ZipFile(output, "x")`).
* Limitations: per BUILD_PIPELINE.md, producing the ZIP does not mean
  the combined module was validated on a device.
* Verification: the hash guard; unpacking and inspecting the ZIP.

### tools/build_dex_trial.py

* Purpose: build a one-boot Android compatibility trial JAR against the
  ROM's exact framework: patches `ContentResolver.call` in a copied
  framework to answer only SystemUI's DeX status query locally, then
  verifies the rebuilt dex against the source (string/type/proto/
  field/method tables, per-class member lists, only the intended method
  changed), fixes the hiddenapi section alignment for ART 16, and
  packages a KernelSU trial ZIP with checksums.
* Inputs: `out/rom/stage/framework_patched.jar` (hash-pinned:
  `b80e77ec...3fa3cda`), Java, baksmali/smali, and a Windows-path
  `zipalign.exe` under `~/AppData/Local/Android/Sdk/build-tools/36.0.0`.
* Outputs: `out/rom/crash-test/<uuid>/` containing `framework.jar`,
  `aligned.jar` and `oneui_dex_trial.zip` (module.prop, post-fs-data.sh,
  aasa.rule, checksums, trial.jar).
* CLI: none — the module `__main__` block runs with no arguments and
  reads only the pinned paths. It creates a fresh temp build folder
  under `out/rom/crash-test` per run.
* Error behavior: `check(...)` raises ValueError on every deviation
  ("use a fresh work directory", "base changed", "unexpected source",
  "unexpected code changes", "not enough padding for aligned
  metadata", ...). No activation marker is packaged — each trial
  requires explicit arming after ART preflight.
* Rerun safety: fresh temp dir per run; refuses to reuse.
* Limitations: (1) it references `tools/oneui_dex_trial/` for the
  module files, a directory that is not present in this public
  repository, so the packaging step cannot run as-is here; (2) the
  zipalign path is a Windows-specific hard-code; (3) the base JAR hash
  is session-pinned.
* Verification: the built-in dex comparison; ART preflight on device.

### tools/build_audio_trial.py

* Purpose: one-shot Samsung audioserver compatibility trial based on
  the tested UI build: copies the tested `UidPackageState.writeToParcel`
  body from the stock framework into the trial framework, adjusts the
  `XmosPermCtl.get` transaction code, and writes a `checksums` file
  listing both base hashes and the two trial JARs.
* Inputs: hash-pinned inputs under `out/` (`out/xmos/fw/framework.jar`,
  `out/rom/crash-test/aligned.jar`, `out/rom/stage/services_patched.jar`)
  and a Windows-path `zipalign.exe` under `~/AppData/Local/Android/Sdk`.
* Outputs: `out/rom/audio-trial/{framework.jar,services.jar,checksums}`
  (plus temporary `raw-<name>` JARs).
* CLI: none — the `__main__` block takes no arguments and reads only
  the pinned paths.
* Error behavior: `require(...)` raises "Unsupported input for the
  onyx audio trial" on any hash or layout deviation (method sizes
  34/96, instruction opcodes, entry lists, zip content).
* Rerun safety: rewrites the outputs each run; zipalign refuses to
  overwrite via its own `-f` (forced).
* Limitations: session-pinned hashes; Windows-specific zipalign path;
  the referenced `out/` artifacts are not in this repository.
* Verification: built-in hash checks and zip verification.

### tools/oneui_onyx_power/build.py

* Purpose: build a single-resource RRO (`OnyxPower.apk`) carrying the
  tested Global onyx `power_profile.xml` (6500 mAh) extracted from
  FrameworkOverlayOnyxGL.apk, and write the KernelSU module checksums
  file.
* Inputs: arg 1 = the Global overlay APK (SHA-256 pinned:
  `a783cb82...84ee6`), arg 2 = fresh output directory.
* Outputs: `<out>` with `OnyxPower.apk` and `checksums` (module.prop,
  post-fs-data.sh, service.sh, the APK, plus the recorded hash of the
  product overlay it must coexist with).
* Dependencies: Android SDK Build Tools 36.0.0 (aapt2, zipalign,
  apksigner) found via `ANDROID_HOME` / `ANDROID_SDK_ROOT` or the
  platform default path; platform `android-36`; the debug keystore
  `~/.android/debug.keystore` (see GETTING_STARTED.md for how to create
  it for local development only).
* CLI (sys.argv): `python tools/oneui_onyx_power/build.py
  local/inputs/FrameworkOverlayOnyxGL.apk local/work/power-rro`.
* Example: exactly that command appears in BUILD_PIPELINE.md section F.
* Error behavior: `SystemExit("Unknown onyx Global overlay")` on hash
  mismatch; `out.mkdir(exist_ok=False)` refuses an existing output
  directory; `apksigner verify` runs at the end and a final zip read
  compares the baked profile against the source ("Profile mismatch").
* Rerun safety: output directory must not exist (create a fresh one).
* Modifies: only its output directory.
* Limitations: per BUILD_PIPELINE.md, an end-to-end Linux trial of this
  source update has not been done yet; check SDK tool versions and
  compare the binary XML against the input.
* Verification: apksigner verify + the final profile comparison +
  checksums file; on-device overlay lookup check lives in the module's
  service.sh.

### tools/update_source_manifest.py

* Purpose: record SHA-256 hashes of every Git-visible source file
  (cached + untracked, excluding ignored files and the manifest itself)
  into SOURCE_MANIFEST.json.
* Inputs: the repository working tree; requires `git` on PATH.
* Outputs: `SOURCE_MANIFEST.json` (path + sha256 per file).
* CLI: no arguments (repo root is derived from `__file__`).
* Error behavior: plain subprocess failures propagate.
* Rerun safety: full rewrite each run.
* Modifies: SOURCE_MANIFEST.json only.
* Verification: CI re-verifies every recorded hash on push (see
  section 10).

-----------------------------------------------------------------------

## 7. KernelSU module sources (tools/)

These directories are module sources (installed by a KernelSU module
manager on the device). They are trials: do not enable them all
together. Common patterns: identity check
(`getprop ro.product.vendor.device` = onyx), SHA-256 guard of the exact
file they touch, an armed/pending/repeat marker protocol for one-boot
experiments, and health.log capture after boot.

### tools/oneui_daily_support

* Purpose: support module for the experimental image candidate. After
  boot completed (+20 s): marks SIM database readiness (`sim_db_ready`
  / `sim2_db_ready`), disables `restricted_networking_mode`, disables
  the Samsung Galaxy Store user app, and — only if
  `/system/lib64/libinputreader.so` matches the pinned hash
  `dc23c26f...9cf0a0e` and the helper matches `0db200de...b04efd` —
  starts the bundled DeX virtual touchpad helper; then runs
  `retry/service.sh` (the Samsung helper retry guard).
* Files: `module.prop`, `service.sh`, `sepolicy.rule` (system_app read
  access to `vendor_sysfs_xm_power`), `skip_mount`.
* Runtime: `#!/system/bin/sh`, `set -eu`; logs to `health.log`; exits 0
  when boot never completes after 200 s.
* Packaging: `tools/package_daily_support.py`.
* Verification: hashes checked at runtime before starting the helper.

### tools/oneui_onyx_retry

* Purpose: stop only the three known Samsung helpers
  (`ss_conn_daemon2_service`, `DR-daemon`, `BCS-daemon`) after repeated
  exits on onyx: verifies their pinned checksums (`checksums` file:
  ss_conn_daemon2, ddexe, connfwexe), counts restarts across three
  16 s windows and stops a service after >= 3 exits; bails out when a
  USB serial console (`/dev/android_ssusbcon`) is present or the module
  is disabled.
* Files: `module.prop`, `service.sh`, `checksums`. Its `service.sh` and
  `checksums` are also embedded into the daily support ZIP as
  `retry/`.
* Verification: sha256sum -c against the bundled checksums at runtime.

### tools/oneui_active_stream_trial

* Purpose: one-boot audio stream patch trial with the validated
  Bluetooth routing configuration. `post-fs-data.sh` bind-mounts its
  `services.jar` over `/system/framework/services.jar` and
  `primary.xml` over `/vendor/etc/audio/audio_module_config_primary.xml`
  when armed (or on `repeat` with a `boot-pending` boot-id marker);
  `service.sh` then verifies mountinfo coverage, that both mounted
  files match the staged copies, that system_server/audioserver survived
  20 s, that `media.audio_policy` is registered, dumps the crash buffer
  to `boot-crash.log` and clears the pending marker.
* Verification: `sha256sum` of the mounted files vs staged copies;
  service health output.

### tools/oneui_backlight_trial

* Purpose: one-boot test of the Xiaomi composer direct backlight path.
  `post-fs-data.sh` verifies `libsdmdal.so`'s pinned hash
  (`c9be0336...934146b`), saves the previous
  `ro.vendor.display.hwc_set_backlight` value and sets the property via
  resetprop when armed/repeat; `service.sh` verifies boot, a stable
  system_server, the property and a running display composer, then
  dumps the crash buffer and clears the marker.
* Verification: runtime property/service checks + boot-crash.log.

### tools/oneui_settings_battery

* Purpose: SELinux-only module granting Samsung Settings read access to
  the onyx battery sysfs node (`allow system_app
  vendor_sysfs_xm_power ...`). Ships `module.prop` and `sepolicy.rule`
  only; no service script.
* Verification: on-device battery information screen (see
  docs/img/battery-information.jpg).

### tools/oneui_dex_touchpad

* Purpose: create the Samsung virtual `sec_touchpad` device after
  Android startup on the tested onyx InputReader.
  * `sec_touchpad.c` is the uinput helper: builds a BUS_VIRTUAL,
    vendor 0x04e8 (Samsung) pointer device named `sec_touchpad` with the
    MT axes 1280x2772 and parks. Compiled with the NDK clang (example
    command in BUILD_PIPELINE.md section E).
  * `service.sh` waits up to 240 s for boot, verifies the pinned
    libinputreader hash and the helper hash, refuses when
    `disable`/`remove` markers exist or the device is already present,
    then starts the helper detached and confirms it within 2 s.
* Verification: runtime hash checks + `/proc/bus/input/devices` probe.

### tools/oneui_onyx_power

* Purpose: install the power-profile RRO (built by
  `tools/oneui_onyx_power/build.py`) as an overlayfs lowerdir over
  `/product/overlay`. `post-fs-data.sh` verifies the bundled
  `checksums` (which pins the replaced product overlay's hash, the
  vendor Global overlay and the module files), refuses when
  `disable`/`remove` exist or the target APK is already present, and
  mounts the overlay read-only when armed/repeat. `service.sh` then
  checks `cmd overlay lookup` resolves to `org.oneui.onyx.power` and
  `dumpsys batterystats --power-profile` reports
  `battery.capacity=6500.0` and the Xiaomi cluster layout.
* Verification: runtime overlay lookup + power-profile dump.

### tools/oneui_daily_permissions.xml

* Purpose: static permissions XML (a data file, not a script) listing
  the default permissions granted to the ported system applications;
  installed by the ROM packaging as a default-permissions file.

### tools/qesd_bridge_trial

* Purpose: one-boot diagnostic host of the original Infinity X QESD
  implementation.
  * `QesdBridge.java` — a foreground `app_process` program that, as
    system UID, builds `vendor.qti.frameworks.utils.QesdkSysServiceImpl`
    and publishes it as `vendor.qti.qesdsys.IQesdSys/default`, refusing
    when the service is already registered or the caller is not UID
    1000. Needs `bridge.jar` / `impl.apk` on `CLASSPATH`.
  * `run.sh` — manual launcher for `/data/local/tmp/qesd_bridge_trial`.
  * `post-fs-data.sh` — when armed, verifies `checksums`, requires the
    VINTF manifest dir to exist and the QESD service XML to be absent,
    then overlayfs-mounts `extra/vendor.qti.qesdsys.service.xml` over
    `/system_ext/etc/vintf/manifest`.
  * `service.sh` — copies bridge.jar/impl.apk into a runtime dir owned
    0:1000, then runs the bridge as UID 1000 with stdout/stderr piped
    through `cat` so Binder services never receive the module's private
    log descriptor; waits for boot completed first.
* Verification: the bridge's own registration checks and run.log.

-----------------------------------------------------------------------

## 8. APK / overlay sources (tools/)

### tools/xmos_dt2w

* Purpose: double-tap-to-wake for the port: Samsung SystemUI never
  listens to the onyx double-tap sensor, so this app enables the touch
  gesture node
  (`/sys/class/touch/touch_dev/gesture_double_tap_enabled`), holds a
  persistent specialUse foreground service listening to the double-tap
  sensor, and wakes the screen on tap (honoring the user's
  `double_tab_to_wake_up` setting). `Boot.java` re-arms it on
  LOCKED_BOOT_COMPLETED / BOOT_COMPLETED.
* Files: `AndroidManifest.xml` (package `org.xmos.dt2w`, WAKE_LOCK +
  specialUse FGS), `src/org/xmos/dt2w/{Boot,Dt2wService}.java`.
* Build: requires aapt2, javac, d8, zipalign, apksigner (per
  BUILD_PIPELINE.md, fully automated packaging commands have not been
  added yet; the built APK is baked into the image as
  `app/XmosDt2w/XmosDt2w.apk` by rom_bake.sh, with
  `xmos-dt2w-perms.xml` as its default-permissions file).
* Verification: manual build + device gesture testing; per
  BUILD_PIPELINE.md, do not sign with an arbitrary key as a Samsung
  shared UID package.

### tools/xmos_nfc_rro

* Purpose: static RRO for Samsung's Nfc app: sets
  `enable_oem_extension` to false so SecNfc does not wait for the
  missing OEM extension to trigger boot on non-Samsung kernels (see the
  comment in bools.xml). Target `com.android.nfc/NfcCustomization`,
  static, priority 900.
* Files: `AndroidManifest.xml` (package `org.xmos.overlay.nfc`),
  `res/values/bools.xml`.
* Build: same aapt2/d8/apksigner toolchain as xmos_dt2w; the built APK
  is baked as `overlay/XmosNfcOverlay.apk` by rom_bake.sh.
* Verification: device NFC boot test.

-----------------------------------------------------------------------

## 9. Tests and manifests

### tests/test_developer_tools.py

* Purpose: behavior tests for the developer tools that can run without
  firmware or a Linux image environment. Three cases:
  1. `test_copy_idempotence_and_mismatch` — runs
     `tools/stage_from_infinity.py` twice with `--write` against a
     synthetic donor tree (idempotent), then changes a donor file and
     asserts the refusal + that the staged file is untouched.
  2. `test_missing_inputs_are_reported` — `preflight.py inputs` against
     an empty root reports MISSING and exits 1.
  3. `test_firmware_archive_mismatch_is_reported` — `preflight.py
     archives` against a synthetic root with a wrong firmware file
     reports HASH MISMATCH and exits 1.
* Run: `python3 -m unittest discover -s tests -v` (also run in CI).
* Dependencies: Python standard library only.

### requirements.txt

* Pins `lz4==4.4.5` and `pyelftools==0.33` — the versions observed in
  the development environment (used by oneui_extract.py and patch_edm.py
  respectively).

### SOURCE_MANIFEST.json

* Purpose: SHA-256 of every Git-visible source file (116 entries at the
  time of writing), regenerated by `tools/update_source_manifest.py`.
  Verified on every CI run so any source change without a manifest
  update is visible.
* Verification: the CI "Source manifest" step.

-----------------------------------------------------------------------

## 10. Dependency graph

How the tools chain together, from donor firmware to verified images:

```mermaid
flowchart TD
    subgraph Extract
        FW[Samsung firmware zip / AP tar.md5] --> OEX[xmos/oneui_extract.py]
        OTA[Infinity X full OTA zip] --> PEX[tools/payload_extract.py]
        OEX --> SIMG[samsung-*.img]
        PEX --> IIMG[infinity-*.img]
    end
    subgraph Stage
        SIMG --> UNP[tools/unpack.sh]
        UNP --> TREE["$ONEUI_WORK/&lt;part&gt; tree"]
        UNP --> META["$ONEUI_WORK/meta fs_config + file_contexts"]
        META --> MC[tools/meta_check.py]
        TREE --> MC
        IIMG --> STFI[tools/stage_from_infinity.py]
        STFI --> STAGE[local stage dir]
    end
    subgraph Patch
        DL[tools/download_smali.py] --> SMALI[smali/baksmali 2.5.2]
        SMALI --> PS[xmos/patch_services.py]
        SMALI --> PF[xmos/patch_framework.py]
        PF --> PCAL[xmos/patch_callaudio.py]
        PF --> PSEM[xmos/patch_semims.py]
        PF --> PKN[xmos/patch_knox.py]
        PS --> PKN
        PS --> PBC[xmos/patch_brightness_clock.py]
        PS --> PNFC[xmos/patch_nfc_startup_trial.py]
        SMALI --> PT[xmos/patch_telephony.py]
        DT[xmos/dextool.py] --> PS
        DT --> PBC
        DT --> PNFC
        NAT[nm / llvm-objdump] --> PAF[xmos/patch_audioflags.py]
        NAT --> PF24[xmos/patch_format24.py]
        NAT --> PVS[tools/patch_vibratorservice.py]
        PEL[pyelftools + EDM lib] --> PEDM[xmos/patch_edm.py]
        DIS[manual disassembly] --> PAC[xmos/patch_ac.py]
        REMAP[h+g .dis dumps] --> PRA[xmos/remap_aidl.py]
        PS --> STAGE
        PF --> STAGE
        PCAL --> STAGE
        PSEM --> STAGE
        PKN --> STAGE
        PT --> STAGE
        PAF --> STAGE
        PF24 --> STAGE
        PVS --> STAGE
        PEDM --> STAGE
        PAC --> STAGE
        PRA --> STAGE
        PBC --> STAGE
        PNFC --> STAGE
    end
    subgraph Build
        CLANG[NDK aarch64 clang] --> STP[sec_touchpad helper]
        STP --> PDS[tools/package_daily_support.py]
        SDK[aapt2 / zipalign / apksigner] --> PWR[tools/oneui_onyx_power/build.py]
        TREE --> REP[tools/repack.sh]
        META --> REP
        DEB[tools/debloat lists] --> REP
        STAGE --> BAKE[tools/rom_bake.sh]
        PDS --> BAKE
        PWR --> BAKE
        BAKE --> REP
        REP --> IO[tools/image_output.sh]
        IO --> REPALL[tools/repack_all.sh]
        REP --> SZC[tools/size_check.py]
    end
    subgraph Verify
        REPALL --> FSK[fsck.erofs]
        IO --> SHA[SHA256SUMS]
        FSK --> OK[sha256sum -c SHA256SUMS]
        SHA --> OK
        SZC --> OK
        PFL[tools/preflight.py] --> ENVOK[environment + reference hashes]
        USM[tools/update_source_manifest.py] --> MAN[SOURCE_MANIFEST.json]
        MAN --> CI[CI source-checks.yml]
        TESTS[tests/test_developer_tools.py] --> CI
    end
```

Reading order: oneui_extract.py / payload_extract.py -> unpack.sh ->
meta_check.py -> patchers (they consume the unpacked trees' JARs and
libs; patch_services/patch_framework are chained into
patch_knox/patch_callaudio/patch_semims/patch_brightness_clock) ->
stage_from_infinity.py fills the host-donor files -> repack.sh copies
the tree, applies debloat, calls rom_bake.sh (which pulls the stage)
and calls mkfs.erofs -> repack_all.sh groups the partitions into one
timestamped set -> image_output.sh manages .incomplete/SHA256SUMS ->
size_check.py + fsck.erofs + sha256sum verify.

Note: `build_audio_rom_candidate.sh` and `build_live_candidate.sh` are
session-pinned recipes that sit on top of this chain (they drive
repack.sh / mkfs.erofs directly with recorded manifests and are
documented in section 5).

-----------------------------------------------------------------------

## 11. CI and test coverage

`.github/workflows/source-checks.yml` runs on push and pull_request and
executes four steps:

| Step | What it covers | Tools exercised |
| --- | --- | --- |
| Python syntax | `ast.parse` over every `*.py` in the repo | all xmos/*.py, tools/*.py, tests |
| Shell syntax | `bash -n` over every `tools/*.sh` | unpack.sh, repack.sh, repack_all.sh, rom_bake.sh, image_output.sh, ilerleme.sh, onyx_charge_probe.sh, setup_wsl.sh, build_audio_rom_candidate.sh, build_live_candidate.sh |
| Developer tool behavior | `unittest discover -s tests` | tools/stage_from_infinity.py, tools/preflight.py (inputs + archives paths) |
| Source manifest | every path in SOURCE_MANIFEST.json must exist and match its recorded SHA-256 | all git-tracked files, including every tool above |
| Exclude binary firmware | fails if any `*.img|apk|jar|dex|so|jks|keystore|key|pem` is tracked | repository hygiene guard |

What CI and the tests do NOT cover (by design — they require root
Linux, Java, firmware inputs or a device):

* Every smali and ELF patcher (patch_services, patch_framework,
  patch_telephony, patch_knox, patch_ac, patch_audioflags,
  patch_format24, patch_edm, patch_vibratorservice, remap_aidl,
  patch_brightness_clock, patch_nfc_startup_trial, patch_callaudio,
  patch_semims, patch_camfeature, patch_sepolicy_classes,
  patch_qtidata, patch_ssrm_warning).
* unpack.sh / repack.sh / repack_all.sh / rom_bake.sh runtime behavior
  (only `bash -n` syntax).
* payload_extract, meta_check, size_check, rc_clean,
  package_daily_support, build_dex_trial, build_audio_trial,
  oneui_onyx_power/build.py.
* All KernelSU module sources and APK sources (verified on device via
  the runtime hash guards described above).

Developer-side checks outside CI that are documented for local runs
(GETTING_STARTED.md section 5):

```sh
python tools/preflight.py tools
python -m compileall -q xmos tools
bash -n tools/unpack.sh
bash -n tools/repack.sh
```
