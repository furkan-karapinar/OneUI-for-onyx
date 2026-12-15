#!/system/bin/sh
set -eu
cd "${0%/*}"
exec >trial.log 2>&1
[ ! -e disable ] && [ ! -e remove ] || exit 0
[ -f armed ] || [ -f repeat ] || exit 0
if [ -e pending ]; then
    echo "previous startup not verified"
    exit 0
fi
[ "$(getprop ro.product.vendor.device)" = onyx ]
bb=/data/adb/ksu/bin/busybox
"$bb" sha256sum -c checksums
t=/product/overlay
[ ! -e "$t/OnyxPower.apk" ]
chcon u:object_r:system_file:s0 extra extra/OnyxPower.apk
cat /proc/sys/kernel/random/boot_id >pending
if [ -f armed ]; then mv armed used; fi
sync
"$bb" mount -t overlay -o "ro,lowerdir=$PWD/extra:$t" overlay "$t"
echo mounted
