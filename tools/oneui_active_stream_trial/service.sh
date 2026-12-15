#!/system/bin/sh
set -eu
umask 077
cd "${0%/*}"
test -f repeat && test -f boot-pending || exit 0
test "$(cat boot-pending)" = "$(cat /proc/sys/kernel/random/boot_id)"
exec >health.log 2>&1
bb=/data/adb/ksu/bin/busybox
for attempt in $(seq 1 75); do
    if [ "$(getprop sys.boot_completed)" = 1 ] &&
       service check media.audio_policy | grep -q 'found'; then
        break
    fi
    sleep 2
done
test "$(getprop sys.boot_completed)" = 1
test "$(getprop init.svc.audioserver)" = running
server=$(pidof system_server)
audio=$(pidof audioserver)
test -n "$server" && test -n "$audio"
sleep 20
test "$(pidof system_server)" = "$server"
test "$(pidof audioserver)" = "$audio"
service check media.audio_policy | grep -q 'found'
for path in /system/framework/services.jar /vendor/etc/audio/audio_module_config_primary.xml; do
    awk -v path="$path" '$5 == path { seen = 1 } END { exit !seen }' /proc/1/mountinfo
done
test "$("$bb" sha256sum /system/framework/services.jar | cut -d ' ' -f 1)" = "$("$bb" sha256sum services.jar | cut -d ' ' -f 1)"
test "$("$bb" sha256sum /vendor/etc/audio/audio_module_config_primary.xml | cut -d ' ' -f 1)" = "$("$bb" sha256sum primary.xml | cut -d ' ' -f 1)"
logcat -b crash -d -v brief 2>&1 | cat >boot-crash.log
rm boot-pending
sync
echo healthy

# The ROM init rules publish the Samsung RIL properties. Contacts also
# requires a SettingsProvider marker, which init does not publish.
sim_state=$(getprop gsm.sim.state)
sim_slot_1=${sim_state%%,*}
if [ "$sim_state" != "$sim_slot_1" ]; then
    sim_slot_2=${sim_state#*,}
else
    sim_slot_2=''
fi
mark_sim_phonebook_ready() {
    key=$1
    for attempt in 1 2 3 4 5; do
        if [ "$(settings get global "$key" 2>&1)" = 1 ]; then
            echo "$key=1"
            return
        fi
        settings put global "$key" 1 2>&1 | cat
        sleep 2
    done
    test "$(settings get global "$key" 2>&1)" = 1
}
case "$sim_slot_1" in LOADED|READY) mark_sim_phonebook_ready sim_db_ready ;; esac
case "$sim_slot_2" in LOADED|READY) mark_sim_phonebook_ready sim2_db_ready ;; esac
