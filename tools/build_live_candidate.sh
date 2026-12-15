# Device-side reference recipe (2026-12-15), not a general build entry point.
#
# Recorded on-device offline assembly run of the project device. It only ever
# builds image files under /data/local/tmp and never writes a block device,
# but the path, date stamp and per-partition tree/context layout belong to
# that one session. Read it as the working example of: verifying the onyx
# device identity, refusing to build with a warm battery, then producing
# lz4hc-compressed erofs images with mkfs.erofs plus file contexts and
# verifying each image with fsck.erofs. The supported path for real builds
# remains a Linux build environment; see tools/build_audio_rom_candidate.sh
# and docs/BUILD_PIPELINE_TR.md.
#!/system/bin/sh
# Offline image assembly only. Never writes a block device.
set -eu
cd /data/local/tmp/oneui_image_build_20261215
[ "$(pwd -P)" = /data/local/tmp/oneui_image_build_20261215 ]
[ "$(getprop ro.product.vendor.device)" = onyx ]
mkdir -p images
for part in system vendor product; do
    temp=$(cat /sys/class/power_supply/battery/temp)
    [ "$temp" -lt 450 ] || { echo "battery too warm"; exit 1; }
    [ -d "tree-$part" ]
    [ -f "$part-full-contexts" ]
    echo "building $part"
    LD_LIBRARY_PATH=/vendor/lib64 nice -n 10 mkfs.erofs -z lz4hc,9 -T 1230768000 -L "$part" --mount-point=/ --file-contexts="$part-full-contexts" "images/$part.img" "tree-$part" >"$part-build.log" 2>&1
    fsck.erofs "images/$part.img"
    echo "verified $part"
done
sha256sum images/*.img >images/SHA256SUMS
echo completed
