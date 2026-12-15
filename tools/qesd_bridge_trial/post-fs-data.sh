#!/system/bin/sh
set -eu
cd "${0%/*}"
umask 077
exec >mount.log 2>&1
[ ! -e disable ] && [ ! -e remove ] && [ -e armed ] || exit 0
[ "$(getprop ro.product.vendor.device)" = onyx ]
/data/adb/ksu/bin/busybox sha256sum -c checksums
[ -d /system_ext/etc/vintf/manifest ]
[ ! -e /system_ext/etc/vintf/manifest/vendor.qti.qesdsys.service.xml ]
mv armed used
cat /proc/sys/kernel/random/boot_id >pending
sync
chcon u:object_r:system_file:s0 extra extra/vendor.qti.qesdsys.service.xml
/data/adb/ksu/bin/busybox mount -t overlay -o "ro,lowerdir=$PWD/extra:/system_ext/etc/vintf/manifest" overlay /system_ext/etc/vintf/manifest
echo mounted
