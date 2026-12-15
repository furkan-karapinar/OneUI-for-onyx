#!/system/bin/sh
set -eu
cd "${0%/*}"
umask 077
exec >state.log 2>&1
[ ! -e disable ] && [ ! -e remove ] || exit 0
[ -e armed ] || [ -e repeat ] || exit 0
[ ! -e pending ] || { echo "previous startup not verified"; exit 0; }
[ "$(getprop ro.product.vendor.device)" = onyx ]
echo 'c9be0336bce664f3ecde698a8ceffa90734aad21af199cf33cd535700934146b  /vendor/lib64/libsdmdal.so' | sha256sum -c -
getprop ro.vendor.display.hwc_set_backlight >previous
cat /proc/sys/kernel/random/boot_id >pending
if [ -e armed ]; then mv armed used; fi
sync
/data/adb/ksu/bin/resetprop -n ro.vendor.display.hwc_set_backlight 1
echo "property=$(getprop ro.vendor.display.hwc_set_backlight)"
echo "composer=$(getprop init.svc.vendor.qti.hardware.display.composer)"
