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
sleep 20
state=$(getprop gsm.sim.state)
case "${state%%,*}" in LOADED|READY) settings put global sim_db_ready 1 2>&1 | cat;; esac
case "${state#*,}" in LOADED|READY) settings put global sim2_db_ready 1 2>&1 | cat;; esac
settings put global restricted_networking_mode 0 2>&1 | cat
pm disable-user --user 0 com.sec.android.app.samsungapps 2>&1 | cat
if [ "$(sha256sum /system/lib64/libinputreader.so | cut -d' ' -f1)" = dc23c26feb321834b5c5359775779569fedb410c8360e65c7072bc1019cf0a0e ] &&
   [ "$(sha256sum sec_touchpad | cut -d' ' -f1)" = 0db200de460681ef1f4dbc044981d9950abdb95735d2d0fbb8c47dfa08b04efd ] &&
   ! grep -Fxq 'N: Name="sec_touchpad"' /proc/bus/input/devices; then
    setsid ./sec_touchpad 1280 2772 </dev/null &
fi
sh ./retry/service.sh
echo completed
