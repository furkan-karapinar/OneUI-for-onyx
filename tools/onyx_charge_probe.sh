#!/system/bin/sh
# Read-only measurements. Redirect stdout to a private file before unplugging USB.
set -eu
count=${1:-180}
case "$count" in ''|*[!0-9]*) exit 2;; esac
[ "$count" -gt 0 ] && [ "$count" -le 900 ] || exit 2
b=/sys/class/power_supply/battery
u=/sys/class/power_supply/usb
q=/sys/class/qcom-battery
x=/sys/class/xm_power/charger
echo 'uptime_s level_pct temp_decic status usb_online usb_uV usb_uA batt_uV batt_uA counter_uAh real_type pd_verifed power_max quick_type common_type pump_type pump_max apdo_max'
while [ "$count" -gt 0 ]; do
    read -r now rest < /proc/uptime
    printf '%s' "$now"
    for node in "$b/capacity" "$b/temp" "$b/status" "$u/online" "$u/voltage_now" "$u/current_now" "$b/voltage_now" "$b/current_now" "$b/charge_counter" "$q/real_type" "$q/pd_verifed" "$q/power_max" "$q/quick_charge_type" "$x/charger_common/quick_charge_type" "$x/quick_charge/quick_charge_type" "$x/quick_charge/power_max" /sys/class/xm_power/typec/apdo_max; do
        value=
        IFS= read -r value < "$node" || :
        printf ' %s' "${value:-NA}"
    done
    printf '\n'
    count=$((count-1))
    if [ "$count" -gt 0 ]; then sleep 1; fi
done
