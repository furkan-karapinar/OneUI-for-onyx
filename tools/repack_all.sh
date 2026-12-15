#!/usr/bin/env bash
# Keep all images and their log from this invocation in one output directory.
# Run inside WSL as root: wsl -u root -e bash /mnt/d/OneUI-InfinityX/tools/repack_all.sh
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
source "$repo/tools/image_output.sh"
export ONEUI_WORK=${ONEUI_WORK:-/root/oneui-work}
if (( $# )); then
    images=("$@")
else
    images=(system_ext product system)
fi
declare -A selected=()
outputs=()
for image in "${images[@]}"; do
    case "$image" in system|system_ext|product) ;; *) printf 'Invalid image: %s\n' "$image" >&2; exit 2 ;; esac
    [[ ! -v selected[$image] ]] || { printf 'Duplicate image: %s\n' "$image" >&2; exit 2; }
    selected[$image]=1
    outputs+=("$image.img")
done
label=$(IFS=-; printf '%s' "${images[*]}")
ONEUI_IMAGE_DIR=$(oneui_new_image_dir "${ONEUI_OUT:-$repo/out/rom/images}" "$label")
export ONEUI_IMAGE_DIR
log=$ONEUI_IMAGE_DIR/repack.log
for i in "${images[@]}"; do
    echo "== $i $(date +%T)" | tee -a "$log"
    bash "$repo/tools/repack.sh" "$i" 2>&1 | tee -a "$log" || { echo "HATA: $i paketlenemedi" | tee -a "$log"; exit 1; }
done
oneui_finish_image_dir "$ONEUI_IMAGE_DIR" "${outputs[@]}"
printf 'Image set: %s\n' "$ONEUI_IMAGE_DIR" | tee -a "$log"
echo "ALLDONE $(date +%T)" | tee -a "$log"
