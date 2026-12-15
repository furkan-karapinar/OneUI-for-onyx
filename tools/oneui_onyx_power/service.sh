#!/system/bin/sh
set -eu
cd "${0%/*}"
[ -e pending ] && [ "$(cat pending)" = "$(cat /proc/sys/kernel/random/boot_id)" ] || exit 0
umask 077
exec >health.log 2>&1
for i in $(seq 1 100); do
    [ "$(getprop sys.boot_completed)" = 1 ] && break
    sleep 2
done
[ "$(getprop sys.boot_completed)" = 1 ]
pid=$(pidof system_server)
sleep 25
[ "$(pidof system_server)" = "$pid" ]
cmd overlay lookup --verbose android android:xml/power_profile 2>&1 | grep 'Best matching.*org.oneui.onyx.power'
dumpsys batterystats --power-profile 2>&1 | cat >active.txt
grep -F 'battery.capacity=6500.0' active.txt
grep -F 'cpu.clusters.cores=[2.0, 3.0, 2.0, 1.0]' active.txt
rm pending
echo healthy
