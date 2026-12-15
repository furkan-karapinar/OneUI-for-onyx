#!/system/bin/sh
set -eu
cd "${0%/*}"
umask 077
exec >health.log 2>&1
[ "$(getprop ro.product.vendor.device)" = onyx ]
for i in $(seq 1 100); do
    [ "$(getprop sys.boot_completed)" = 1 ] && break
    sleep 2
done
[ "$(getprop sys.boot_completed)" = 1 ]
guard() {
    svc=$1
    [ "$(getprop "init.svc.$svc")" = restarting ] || return 0
    start=$(getprop "init.svc_debug_pid.$svc")
    [ -n "$start" ] || return 0
    printf '%s %s\n' "$svc" "$start" >>observed
}
check() {
    [ ! -e disable ] && [ ! -e remove ] || exit 0
    [ ! -e /dev/android_ssusbcon ] || exit 0
    /data/adb/ksu/bin/busybox sha256sum -c checksums
}
check
for i in 1 2 3; do
    : >observed
    for svc in ss_conn_daemon2_service DR-daemon BCS-daemon; do guard "$svc"; done
    [ -s observed ] || exit 0
    sleep 16
    check
    logcat -b all -t 20000 -v brief -s init:I 2>&1 |
        grep -E "Service '(ss_conn_daemon2_service|DR-daemon|BCS-daemon)' .*exited with status" >exits || :
    while read -r svc previous; do
        current=$(getprop "init.svc_debug_pid.$svc")
        [ -n "$current" ] && [ "$current" != "$previous" ] || continue
        [ "$(getprop "init.svc.$svc")" = restarting ] || continue
        exits=$(grep -Fc "Service '$svc' (pid " exits || :)
        [ "$exits" -ge 3 ] || continue
        [ "$(getprop "init.svc.$svc")" = restarting ] || continue
        /system/bin/stop "$svc"
        echo "$svc exits=$exits state=$(getprop "init.svc.$svc")"
    done <observed
done
