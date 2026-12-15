#!/system/bin/sh
set -eu
cd "${0%/*}"
umask 077
exec >state.log 2>&1
attempt=0
while [ "$(getprop sys.boot_completed)" != 1 ]; do
    attempt=$((attempt+1))
    [ "$attempt" -le 120 ] || { echo "startup timeout"; exit 1; }
    sleep 2
done
[ ! -e disable ] && [ ! -e remove ] || exit 0
check() {
    actual=$(sha256sum "$1")
    [ "${actual%% *}" = "$2" ] || { echo "unsupported file $1"; exit 1; }
}
check /system/lib64/libinputreader.so dc23c26feb321834b5c5359775779569fedb410c8360e65c7072bc1019cf0a0e
check ./sec_touchpad 0db200de460681ef1f4dbc044981d9950abdb95735d2d0fbb8c47dfa08b04efd
present() {
    grep -Fxq 'N: Name="sec_touchpad"' /proc/bus/input/devices
}
if present; then
    echo "already present"
    exit 0
fi
setsid ./sec_touchpad 1280 2772 </dev/null &
child=$!
sleep 2
if kill -0 "$child" && present; then
    echo "ready pid=$child"
else
    echo "device creation failed"
    exit 1
fi
