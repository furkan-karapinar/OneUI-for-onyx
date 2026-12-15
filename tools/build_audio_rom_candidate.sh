# Session-pinned reference recipe (2026-12-15), not a general build entry point.
#
# This script is the recorded module-free audio candidate build of the project
# device. It refuses to run unless the pinned out/rom/reconcile-2026-12-15
# manifest and the recorded input hashes match, so another developer's tree
# will normally stop at those checks by design. Read it as the working example
# of: verifying stage/vendor/Bluetooth inputs, then producing a fresh
# timestamped image set with erofs-utils while preserving SELinux xattrs.
# For your own candidate, generate your own build-inputs manifest with
# sha256sum and adjust the recorded hashes.
#!/usr/bin/env bash
# Build the module-free audio candidate without contacting the phone.
set -euo pipefail

fail() { printf '%s\n' "$*" >&2; exit 1; }
[[ $# -le 1 ]] || fail "Usage: $0 [OUTPUT_PARENT]"
(( EUID == 0 )) || fail "Run in the Linux build environment as root to preserve xattrs."
for tool in mkfs.erofs fsck.erofs getfattr sha256sum python3; do
    command -v "$tool" >/dev/null || fail "Missing build tool: $tool"
done

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
source "$repo/tools/image_output.sh"
base_work=$(realpath -e -- "${ONEUI_WORK:-/root/oneui-work}")
vendor_source=$(realpath -e -- "${ONEUI_VENDOR_TREE:-/root/vendor_ix/tree}")
stage=$(realpath -e -- "$repo/out/rom/stage-reconciled")
base_images=$(realpath -e -- "$repo/out/rom")
bt_xml=$(realpath -e -- "$repo/out/rom/active-stream-test/primary.xml")
[[ -d "$base_work/system" && -d "$base_work/meta" ]] || fail "Missing One UI source or metadata."
[[ "$base_work" != /mnt/* && "$vendor_source" != /mnt/* ]] || fail "Use Linux source trees with SELinux xattrs."
system_label=$(getfattr --only-values -n security.selinux "$base_work/system/system/framework/services.jar" 2>/dev/null | tr -d '\000')
[[ "$system_label" == u:object_r:system_file:s0 ]] || fail "System source lost its SELinux label."

vendor_xml=etc/audio/audio_module_config_primary.xml
[[ -f "$vendor_source/$vendor_xml" && ! -L "$vendor_source/$vendor_xml" ]] || fail "Invalid vendor XML path."
vendor_label=$(getfattr --only-values -n security.selinux "$vendor_source/$vendor_xml" 2>/dev/null | tr -d '\000')
[[ "$vendor_label" == u:object_r:vendor_configs_file:s0 ]] || fail "Vendor source lost its SELinux label."

# The manifest pins the exact stage, reused images and build recipe for this
# candidate. A later experiment with different inputs needs its own manifest.
(
    cd "$repo"
    sha256sum --check --status out/rom/reconcile-2026-12-15/build-inputs.sha256
) || fail "Pinned candidate inputs changed. Refusing to mix image sets."
sha256sum --check --status <<EOF
6cb65bbac5b927cc3d961fdbb688283d04e049220ccb0fbf51d82433d3543251  $vendor_source/$vendor_xml
dc52bdd2128eaa0cfcc2a6f85468705f48c14cef1b6ad48ec5a1ee2b79e16f44  $bt_xml
EOF
python3 -c 'import sys, xml.etree.ElementTree as e; e.parse(sys.argv[1])' "$bt_xml"

work=$(mktemp -d)
cleanup() {
    rm -rf -- "$work"
}
trap cleanup EXIT
out=$(oneui_new_image_dir "${1:-${ONEUI_OUT:-$repo/out/rom/images}}" rom-audio)
ln -s -- "$base_work/system" "$work/system"
ln -s -- "$base_work/meta" "$work/meta"
mkdir "$work/vendor"
cp -a -- "$vendor_source/." "$work/vendor/"
# Overwrite the copy in place so owner, mode and label stay intact.
target=$(realpath -e -- "$work/vendor/$vendor_xml")
[[ "$target" == "$work/vendor/$vendor_xml" ]] || fail "Vendor XML resolves outside the expected path."
cat -- "$bt_xml" >"$target"
mkfs.erofs -z lz4hc -T 1230768000 --mount-point=/vendor "$out/vendor.img" "$work/vendor"

# Reuse the known-working baseline for the other two logical partitions.
cp -- "$base_images/product.img" "$base_images/system_ext.img" "$out/"
env -u ONEUI_IXPOL -u ONEUI_IXBT -u ONEUI_EXT4 -u ONEUI_FORCECOMPILE \
    ONEUI_STAGE="$stage" ONEUI_WORK="$work" ONEUI_IMAGE_DIR="$out" \
    ONEUI_BAKE="$repo/tools/rom_bake.sh" ONEUI_FAST=1 ONEUI_Z=lz4 ONEUI_TIMESTAMP=0 \
    ONEUI_IXVOLD=1 ONEUI_SAMVOLD=1 ONEUI_IXSECILC=1 ONEUI_XMLOG=1 \
    bash "$repo/tools/repack.sh" system
for partition in system vendor system_ext product; do
    fsck.erofs "$out/$partition.img"
done
oneui_finish_image_dir "$out" system.img vendor.img system_ext.img product.img
printf 'Verified image candidates: %s\n' "$out"
