#!/system/bin/sh
set -eu
cd "${0%/*}"
umask 077
[ -e pending ] || exit 0
[ "$(cat pending)" = "$(cat /proc/sys/kernel/random/boot_id)" ] || exit 0
exec >health.log 2>&1
for i in $(seq 1 100); do
    [ "$(getprop sys.boot_completed)" = 1 ] && break
    sleep 2
done
[ "$(getprop sys.boot_completed)" = 1 ]
server=$(pidof system_server)
[ -n "$server" ]
sleep 20
[ "$(pidof system_server)" = "$server" ]
[ "$(getprop ro.vendor.display.hwc_set_backlight)" = 1 ]
[ "$(getprop init.svc.vendor.qti.hardware.display.composer)" = running ]
logcat -b crash -d -v brief 2>&1 | cat >boot-crash.log
rm pending
echo healthy
