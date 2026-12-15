#!/system/bin/sh
set -eu
umask 077
cd "${0%/*}"
trial_jar=services.jar
manifest=checksums
if [ -f nfc-armed ]; then
    test ! -e nfc-used
    test ! -e boot-pending
    mv nfc-armed nfc-used
    trial_jar=services-nfc.jar
    manifest=checksums-nfc
elif [ -f repeat ]; then
    if [ -e boot-pending ]; then
        mv repeat repeat-suspended
        sync
        exit 0
    fi
    cat /proc/sys/kernel/random/boot_id >boot-pending
else
    test -f armed || exit 0
    test ! -e used || exit 0
    mv armed used
fi
sync
exec >trial.log 2>&1
test "$(getprop ro.product.vendor.device)" = onyx
bb=/data/adb/ksu/bin/busybox
service_jar=/system/framework/services.jar
audio_xml=/vendor/etc/audio/audio_module_config_primary.xml
test -f "$service_jar" && test ! -L "$service_jar"
test -f "$audio_xml" && test ! -L "$audio_xml"
"$bb" sha256sum -c "$manifest"
/apex/com.android.art/bin/dexdump -c "$trial_jar"
chcon u:object_r:system_file:s0 "$trial_jar"
chcon u:object_r:vendor_configs_file:s0 primary.xml
"$bb" mount -o bind "$PWD/primary.xml" "$audio_xml"
if ! "$bb" mount -o bind "$PWD/$trial_jar" "$service_jar"; then
    "$bb" umount "$audio_xml"
    exit 1
fi
echo mounted
