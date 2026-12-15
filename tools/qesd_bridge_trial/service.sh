#!/system/bin/sh
set -eu
cd "${0%/*}"
umask 077
[ -e pending ] && [ "$(cat pending)" = "$(cat /proc/sys/kernel/random/boot_id)" ] || exit 0
for i in $(seq 1 100); do
    [ "$(getprop sys.boot_completed)" = 1 ] && break
    sleep 2
done
[ "$(getprop sys.boot_completed)" = 1 ]
runtime=/data/local/tmp/oneui_qesd_runtime
mkdir -p "$runtime"
chown 0:1000 "$runtime"
chmod 750 "$runtime"
cp bridge.jar impl.apk "$runtime/"
chown 0:1000 "$runtime/bridge.jar" "$runtime/impl.apk"
chmod 640 "$runtime/bridge.jar" "$runtime/impl.apk"
export CLASSPATH=$runtime/bridge.jar:$runtime/impl.apk
# Pipe stdout/stderr so Binder services never receive our private log descriptor.
su 1000 -c "CLASSPATH=$CLASSPATH exec app_process /system/bin QesdBridge --publish" 2>&1 | cat >run.log
