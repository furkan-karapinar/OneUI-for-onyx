#!/system/bin/sh
set -eu
umask 077
cd /data/local/tmp/qesd_bridge_trial
export CLASSPATH=$PWD/bridge.jar:$PWD/impl.apk
exec app_process /system/bin QesdBridge --publish
