#!/usr/bin/env bash
# Bake the takeover fixes into a One UI build tree (ROM-01 plan, docs/ROM-01-plan.md).
# Called by repack.sh after debloat: rom_bake.sh <system|product|system_ext> <build_dir>
# Inputs come from $ONEUI_STAGE (default <repo>/out/rom/stage), filled from the takeover staging.
# Replaced files keep the original's owner, mode and xattrs (content written in place);
# new files get root:root 0644/0755 and u:object_r:system_file:s0.
set -euo pipefail
name=$1; b=$2
repo=$(cd "$(dirname "$0")/.." && pwd)
st=${ONEUI_STAGE:-$repo/out/rom/stage}
die() { printf 'rom_bake: %s\n' "$*" >&2; exit 1; }
replace() {  # replace <stage file> <path in tree>
    [[ -f "$st/$1" ]] || die "stage dosyasi yok: $1"
    [[ -f "$b/$2" ]] || die "agacta yok: $2"
    cat "$st/$1" > "$b/$2"; echo "  degistirildi: $2"
}
add() {  # add <stage file> <path in tree> [context]
    [[ -f "$st/$1" ]] || die "stage dosyasi yok: $1"
    local d; d=$(dirname "$b/$2")
    mkdir -p "$d"; chown 0:0 "$d"; chmod 755 "$d"
    setfattr -n security.selinux -v "u:object_r:system_file:s0" "$d" 2>/dev/null || true
    install -o 0 -g 0 -m 644 "$st/$1" "$b/$2"
    setfattr -n security.selinux -v "${3:-u:object_r:system_file:s0}" "$b/$2"
    echo "  eklendi: $2"
}
prop() {  # prop <key=value> into system/build.prop (replace if present)
    local k=${1%%=*} f="$b/system/build.prop"
    if grep -q "^$k=" "$f"; then sed -i "s|^$k=.*|$1|" "$f"; else printf '%s\n' "$1" >> "$f"; fi
}
case "$name" in
system)
    echo "rom_bake: system"
    replace services_patched.jar          system/framework/services.jar
    replace ixaudio/trial.jar             system/framework/framework.jar   # framework_patched + SystemUI launcher sorgu korumasi (telefonda dogrulandi)
    # Infinity X audioserver (system_ext/lib64/hw/ix) + eslesen One UI istemci kutuphaneleri: ses calisir (telefonda dogrulandi)
    replace ixaudio/launch                system/bin/audioserver
    for f in libaudioclient.so audiopolicy-aidl-cpp.so audioflinger-aidl-cpp.so; do replace ixaudio/client/$f system/lib64/$f; done
    prop ro.audio.ihaladaptervendorextension_enabled=true
    # Bluetooth: Samsung com.android.bt Infinity X ses HAL'inin A2DP offload oturumunu acmiyor (ses yok,
    # AVRCP yok). Infinity X BT modulu denendi: acilista recovery (2026-12-14). Yalniz ONEUI_IXBT=1 ile.
    add xmos_bt.rc system/etc/init/xmos_bt.rc   # A2DP offload kapali (yazilim yolu)
    add xmos_dt2w.rc system/etc/init/xmos_dt2w.rc   # cift dokunma hareketi surucude acik
    if [[ -n "${ONEUI_IXBT:-}" ]]; then
        rm -f "$b/system/apex/com.android.bt.apex"
        add ix_bt.capex system/apex/com.android.bt.capex
    fi
    prop xmos.audio.communication_strategy=1
    replace telephony-common_patched.jar  system/framework/telephony-common.jar
    # Samsung Kisiler SIM rehberi: ril.ICC_TYPE/initPB/currentcardstatus (telephony yamasi ile birlikte)
    add xmos_simpb.rc system/etc/init/xmos_simpb.rc
    # Ayarlar: pil sagligi/dongu (Xiaomi dugumleri), 6500 mAh, EID gizli, Music Share + Buds oto gecis gizli
    # (orijinal v2 imza blogu korunur; sistem uygulamasinda dogrulanmiyor ama blok sart)
    replace SecSettings_xmos.apk system/priv-app/SecSettings/SecSettings.apk
    rm -rf "$b/system/priv-app/SecSettings/oat"
    # Kablosuz DeX telefon touchpad modu: InputReader yamasi + sanal sec_touchpad aygiti
    replace libinputreader_xmos.so system/lib64/libinputreader.so
    # sec_touchpad sanal aygiti: kendi SELinux alani acilisi bozdu (2026-12-15) -> simdilik ROM'da yok
    replace surfaceflinger_patched        system/bin/surfaceflinger
    # Samsung init (libddp, sec_* kernel hooks) restarts the phone right after first stage on the
    # Xiaomi kernel; the takeover ran under the Infinity X init. Test: Infinity X second-stage init.
    # (Infinity X init denendi: daha erken resetledi -> Samsung init kalıyor)
    replace libvibratorservice_xmos.so    system/lib64/libvibratorservice.so
    replace libedmnativehelper_xmos.so    system/lib64/libedmnativehelper.so
    replace libaudio_aidl_conversion_common_cpp_xmos.so system/lib64/libaudio_aidl_conversion_common_cpp.so
    replace libaudio_aidl_conversion_common_ndk_xmos.so system/lib64/libaudio_aidl_conversion_common_ndk.so
    replace libaudioclient_aidl_conversion_xmos.so      system/lib64/libaudioclient_aidl_conversion.so
    replace "libaudiohal@aidl_xmos.so"    "system/lib64/libaudiohal@aidl.so"
    replace guest_task_profiles.json      system/etc/task_profiles.json
    # onyx vendor_sepolicy uses permissions (nlmsg, system firmware_load, ...) Samsung's plat
    # policy lacks; secilc failed on them. Class declarations now match onyx (patch_sepolicy_classes.py).
    # The changed hash makes init compile the split policy at boot instead of the vendor precompiled one.
    replace plat_sepolicy_xmos.cil        system/etc/selinux/plat_sepolicy.cil
    # DEBUG: early-init kayıtçı -> /metadata/xmoslog (bootloop teşhisi; sonra kaldır)
    # DEBUG: init aşama işaretleri (kabuksuz, init builtin write) -> /metadata/xm_*
    r="$b/system/etc/init/hw/init.rc"; tmp=$(mktemp)
    awk -v ixpol="${ONEUI_IXPOL:-}" '
      /^on early-init$/ {print; print "    write /metadata/xm_1_early_init 1"; next}
      /^    exec_start apexd-bootstrap$/ {print "    write /metadata/xm_2_pre_apexd 1"; print; next}
      /^    perform_apex_config --bootstrap$/ {print; print "    write /metadata/xm_3_post_apex_bootstrap 1"; next}
      /^on init$/ {print; print "    write /metadata/xm_4_init 1"; next}
      /^on late-init$/ {print; print "    write /metadata/xm_5_late_init 1"; next}
      /^on post-fs$/ {print; print "    write /metadata/xm_6_post_fs 1"; next}
      /^on post-fs-data$/ {print; print "    write /metadata/xm_7_post_fs_data 1"; next}
      ixpol == "" && $1 == "mkdir" && $2 == "/data/overlays" {
        print
        print "    mkdir /data/overlays/preferences 0771 system system"
        print "    restorecon_recursive /data/overlays/preferences"
        next
      }
      /^on zygote-start$/ {print; print "    write /metadata/xm_8_zygote_start 1"; next}
      /^on boot$/ {print; print "    write /metadata/xm_9_boot 1"; next}
      {print}' "$r" > "$tmp"
    [[ $(grep -c "write /metadata/xm_" "$tmp") -eq 9 ]] || die "init.rc isaretleri eksik"
    if [[ -z "${ONEUI_IXPOL:-}" ]]; then
        [[ $(grep -cx '    mkdir /data/overlays/preferences 0771 system system' "$tmp") -eq 1 ]] ||
            die "init.rc: overlay preferences dizini eklenemedi"
    fi
    cat "$tmp" > "$r"; rm -f "$tmp"; echo "  init.rc: 9 asama isareti"
    cat >> "$r" <<'XPEOF'

# ROM DEBUG: durum fotoğrafları
on property:sys.usb.configfs=2
    setprop sys.usb.configfs 1

on property:sys.usb.config=sec_charging,adb
    setprop sys.usb.config adb

on property:sys.usb.config=sec_charging
    setprop sys.usb.config adb

on property:init.svc.bootanim=running
    write /metadata/xp_bootanim_running "u=${sys.usb.config:-?}/${sys.usb.state:-?}/cfs=${sys.usb.configfs:-?}/udc=${sys.usb.controller:-?} adbd=${init.svc.adbd:-?} zyg=${init.svc.zygote:-?} sf=${init.svc.surfaceflinger:-?} ks=${init.svc.keystore2:-?} vold=${init.svc.vold:-?} sm=${init.svc.servicemanager:-?} bc=${sys.boot_completed:-?} enc=${ro.crypto.state:-?}"

on property:init.svc.zygote=restarting
    write /metadata/xp_zygote_restart "u=${sys.usb.config:-?}/${sys.usb.state:-?}/cfs=${sys.usb.configfs:-?}/udc=${sys.usb.controller:-?} adbd=${init.svc.adbd:-?} zyg=${init.svc.zygote:-?} sf=${init.svc.surfaceflinger:-?} ks=${init.svc.keystore2:-?} vold=${init.svc.vold:-?} sm=${init.svc.servicemanager:-?} bc=${sys.boot_completed:-?} enc=${ro.crypto.state:-?}"

on property:init.svc.surfaceflinger=restarting
    write /metadata/xp_sf_restart "u=${sys.usb.config:-?}/${sys.usb.state:-?}/cfs=${sys.usb.configfs:-?}/udc=${sys.usb.controller:-?} adbd=${init.svc.adbd:-?} zyg=${init.svc.zygote:-?} sf=${init.svc.surfaceflinger:-?} ks=${init.svc.keystore2:-?} vold=${init.svc.vold:-?} sm=${init.svc.servicemanager:-?} bc=${sys.boot_completed:-?} enc=${ro.crypto.state:-?}"

on property:init.svc.servicemanager=restarting
    write /metadata/xp_sm_restart "u=${sys.usb.config:-?}/${sys.usb.state:-?}/cfs=${sys.usb.configfs:-?}/udc=${sys.usb.controller:-?} adbd=${init.svc.adbd:-?} zyg=${init.svc.zygote:-?} sf=${init.svc.surfaceflinger:-?} ks=${init.svc.keystore2:-?} vold=${init.svc.vold:-?} sm=${init.svc.servicemanager:-?} bc=${sys.boot_completed:-?} enc=${ro.crypto.state:-?}"

on property:init.svc.keystore2=restarting
    write /metadata/xp_ks_restart "u=${sys.usb.config:-?}/${sys.usb.state:-?}/cfs=${sys.usb.configfs:-?}/udc=${sys.usb.controller:-?} adbd=${init.svc.adbd:-?} zyg=${init.svc.zygote:-?} sf=${init.svc.surfaceflinger:-?} ks=${init.svc.keystore2:-?} vold=${init.svc.vold:-?} sm=${init.svc.servicemanager:-?} bc=${sys.boot_completed:-?} enc=${ro.crypto.state:-?}"

on property:init.svc.adbd=running
    write /metadata/xp_adbd_running "u=${sys.usb.config:-?}/${sys.usb.state:-?}/cfs=${sys.usb.configfs:-?}/udc=${sys.usb.controller:-?} adbd=${init.svc.adbd:-?} zyg=${init.svc.zygote:-?} sf=${init.svc.surfaceflinger:-?} ks=${init.svc.keystore2:-?} vold=${init.svc.vold:-?} sm=${init.svc.servicemanager:-?} bc=${sys.boot_completed:-?} enc=${ro.crypto.state:-?}"

on property:sys.usb.configfs=1
    write /metadata/xp_usb_cfs "u=${sys.usb.config:-?}/${sys.usb.state:-?}/cfs=${sys.usb.configfs:-?}/udc=${sys.usb.controller:-?} adbd=${init.svc.adbd:-?} zyg=${init.svc.zygote:-?} sf=${init.svc.surfaceflinger:-?} ks=${init.svc.keystore2:-?} vold=${init.svc.vold:-?} sm=${init.svc.servicemanager:-?} bc=${sys.boot_completed:-?} enc=${ro.crypto.state:-?}"

on property:sys.usb.config=mtp,adb
    write /metadata/xp_usb_cfg_mtpadb "u=${sys.usb.config:-?}/${sys.usb.state:-?}/cfs=${sys.usb.configfs:-?}/udc=${sys.usb.controller:-?} adbd=${init.svc.adbd:-?} zyg=${init.svc.zygote:-?} sf=${init.svc.surfaceflinger:-?} ks=${init.svc.keystore2:-?} vold=${init.svc.vold:-?} sm=${init.svc.servicemanager:-?} bc=${sys.boot_completed:-?} enc=${ro.crypto.state:-?}"

on property:sys.usb.config=none
    write /metadata/xp_usb_cfg_none "u=${sys.usb.config:-?}/${sys.usb.state:-?}/cfs=${sys.usb.configfs:-?}/udc=${sys.usb.controller:-?} adbd=${init.svc.adbd:-?} zyg=${init.svc.zygote:-?} sf=${init.svc.surfaceflinger:-?} ks=${init.svc.keystore2:-?} vold=${init.svc.vold:-?} sm=${init.svc.servicemanager:-?} bc=${sys.boot_completed:-?} enc=${ro.crypto.state:-?}"

on property:sys.boot_completed=1
    write /metadata/xp_bootcomplete "u=${sys.usb.config:-?}/${sys.usb.state:-?}/cfs=${sys.usb.configfs:-?}/udc=${sys.usb.controller:-?} adbd=${init.svc.adbd:-?} zyg=${init.svc.zygote:-?} sf=${init.svc.surfaceflinger:-?} ks=${init.svc.keystore2:-?} vold=${init.svc.vold:-?} sm=${init.svc.servicemanager:-?} bc=${sys.boot_completed:-?} enc=${ro.crypto.state:-?}"

on property:init.svc.vold=restarting
    write /metadata/xp_vold_restart "u=${sys.usb.config:-?}/${sys.usb.state:-?}/cfs=${sys.usb.configfs:-?}/udc=${sys.usb.controller:-?} adbd=${init.svc.adbd:-?} zyg=${init.svc.zygote:-?} sf=${init.svc.surfaceflinger:-?} ks=${init.svc.keystore2:-?} vold=${init.svc.vold:-?} sm=${init.svc.servicemanager:-?} bc=${sys.boot_completed:-?} enc=${ro.crypto.state:-?}"

on property:sys.system_server.start_count=2
    write /metadata/xp_ss_crash "u=${sys.usb.config:-?}/${sys.usb.state:-?}/cfs=${sys.usb.configfs:-?}/udc=${sys.usb.controller:-?} adbd=${init.svc.adbd:-?} zyg=${init.svc.zygote:-?} sf=${init.svc.surfaceflinger:-?} ks=${init.svc.keystore2:-?} vold=${init.svc.vold:-?} sm=${init.svc.servicemanager:-?} bc=${sys.boot_completed:-?} enc=${ro.crypto.state:-?}"

XPEOF
    echo "  init.rc: durum fotografi tetikleri"
    for l in libsamsungSoundbooster_plus_legacy.so libaudiosaplus_sec_legacy.so; do
        [[ -f "$b/system/lib64/$l" ]] && : > "$b/system/lib64/$l" && echo "  bosaltildi: system/lib64/$l"
    done
    f="$b/system/etc/floating_feature.xml"
    sed -i 's|MANUFACTURING_TYPE>in_house<|MANUFACTURING_TYPE>jdm<|' "$f"
    grep -q 'MANUFACTURING_TYPE>jdm<' "$f" || die "floating_feature: jdm ayarlanamadi"
    echo "  floating_feature: jdm"
    # Samsung IMS out; Qualcomm IMS (org.codeaurora.ims) comes in via system_ext/product.
    rm -rf "$b/system/priv-app/imsservice"; echo "  kaldirildi: system/priv-app/imsservice"
    for p in ro.config.knox=false ro.config.dmverity=false ro.product_ship=true \
             ro.csc.sales_code=DBT ro.csc.countryiso_code=DE ro.csc.country_code=GERMANY \
             persist.omc.sales_code=DBT ro.config.isolated_compilation_enabled=false \
             audio.offload.disable=1 persist.dbg.volte_avail_ovr=1 \
             persist.dbg.volte_avail_ovr0=1 persist.dbg.volte_avail_ovr1=1 \
             ro.adb.secure=0 ro.logd.kernel=true persist.sys.disable_rescue=true ro.debuggable=1 persist.sys.usb.config=mtp,adb persist.service.adb.enable=1; do prop "$p"; done
    echo "  build.prop: 16 deger (debug adb dahil)"
    ;;
system_ext)
    echo "rom_bake: system_ext"
    add host/system_ext/priv-app/ims/ims.apk                         priv-app/ims/ims.apk
    add host/system_ext/lib64/libimscamera_jni.so                    priv-app/ims/lib/arm64/libimscamera_jni.so
    add host/system_ext/lib64/libimsmedia_jni.so                     priv-app/ims/lib/arm64/libimsmedia_jni.so
    add host/system_ext/framework/qti-telephony-utils.jar            framework/qti-telephony-utils.jar
    add host/system_ext/framework/qti-telephony-hidl-wrapper.jar     framework/qti-telephony-hidl-wrapper.jar
    add host/system_ext/etc/permissions/qti_telephony_utils.xml      etc/permissions/qti_telephony_utils.xml
    add host/system_ext/etc/permissions/qti_telephony_hidl_wrapper.xml etc/permissions/qti_telephony_hidl_wrapper.xml
    add privapp-permissions-xmos-qims.xml                            etc/permissions/privapp-permissions-xmos-qims.xml
    for f in "$st"/ixaudio/hw/ix/*; do f=${f##*/}
        add ixaudio/hw/ix/$f lib64/hw/ix/$f u:object_r:system_lib_file:s0
    done
    chmod 755 "$b/lib64/hw/ix/audioserver"
    # system_ext build.prop system'deki degeri ezer: IX audioserver vendor uzantisi olmadan calismali
    # SMS/VoLTE: Samsung CarrierConfig IMS'i olmayan com.sec.imsservice'e bagliyor -> IX CarrierConfig + Qualcomm IMS RRO
    rm -rf "$b/priv-app/CarrierConfig/oat"
    add ixCarrierConfig.apk  priv-app/CarrierConfig/CarrierConfig.apk
    add XmosImsOverlay.apk   overlay/XmosImsOverlay.apk
    add XmosNfcOverlay.apk   overlay/XmosNfcOverlay.apk   # NFC: SecNfc beklenmesin (enable_oem_extension=false)
    add SystemUI_xmos.apk    priv-app/SystemUI/SystemUI.apk   # fener: 1-5 seviye -> 20-100 (orijinal v3 imza blogu korunur)
    add XmosDt2w.apk         app/XmosDt2w/XmosDt2w.apk   # cift dokunarak uyandir (lineage double_tap sensoru)
    add xmos-dt2w-perms.xml  etc/default-permissions/xmos-dt2w-perms.xml
    add xmos-system-perms.xml etc/default-permissions/xmos-system-perms.xml   # sistem uygulamalari calisma izinleri (73 paket)
    # Arama sesi: call_state/vsid anahtarlarini AIDL HAL'e ceviren QTI uzantisi (Infinity X system_ext'ten)
    add ixaudio/extn/qtiaudiohalvendorextn    bin/qtiaudiohalvendorextn u:object_r:vendor_qtiaudiohalvendorextn_exec:s0
    add ixaudio/extn/qtiaudiohalvendorextn.rc etc/init/qtiaudiohalvendorextn.rc
    chmod 755 "$b/bin/qtiaudiohalvendorextn"
    sed -i 's/^ro.audio.ihaladaptervendorextension_enabled=.*/ro.audio.ihaladaptervendorextension_enabled=true/' "$b/etc/build.prop"
    grep -q qtiaudiohalvendorextn "$b/etc/selinux/system_ext_file_contexts" ||
        printf '\n/system_ext/bin/qtiaudiohalvendorextn u:object_r:vendor_qtiaudiohalvendorextn_exec:s0\n' >> "$b/etc/selinux/system_ext_file_contexts"
    grep -q IHalAdapterVendorExtension "$b/etc/selinux/system_ext_service_contexts" ||
        printf '\nandroid.media.audio.IHalAdapterVendorExtension/default u:object_r:vendor_audioserver_service:s0\n' >> "$b/etc/selinux/system_ext_service_contexts"
    setfattr -n security.selinux -v u:object_r:audioserver_exec:s0 "$b/lib64/hw/ix/audioserver"
    setfattr -n security.selinux -v u:object_r:system_lib_file:s0 "$b/lib64/hw/ix"
    grep -q 'lib64/hw/ix/audioserver' "$b/etc/selinux/system_ext_file_contexts" ||
        printf '\n/system_ext/lib64/hw/ix(/.*)? u:object_r:system_lib_file:s0\n/system_ext/lib64/hw/ix/audioserver u:object_r:audioserver_exec:s0\n' >> "$b/etc/selinux/system_ext_file_contexts"
    for l in libimscamera_jni.so libimsmedia_jni.so; do
        setfattr -n security.selinux -v u:object_r:system_lib_file:s0 "$b/priv-app/ims/lib/arm64/$l"
    done
    ;;
product)
    echo "rom_bake: product"
    add host/product/framework/ims-ext-common.jar        framework/ims-ext-common.jar
    add host/product/etc/permissions/ims_ext_common.xml  etc/permissions/ims_ext_common.xml
    ;;
*) die "bilinmeyen bolum: $name" ;;
esac
# TEŞHİS (ONEUI_IXPOL=1): SELinux dosyalarını Infinity X'inkilerle değiştir (yalnız deney imajı).
if [[ -n "${ONEUI_IXPOL:-}" ]]; then
    case "$name" in system) d="$b/system/etc/selinux";; *) d="$b/etc/selinux";; esac
    src=/root/ixpol/$name/selinux; [[ -d "$src" ]] || die "ixpol yok: $src"
    rm -rf "$d"; cp -a "$src" "$d"; chown -R 0:0 "$d"; find "$d" -type d -exec chmod 755 {} +; find "$d" -type f -exec chmod 644 {} +
    find "$d" -exec setfattr -n security.selinux -v u:object_r:system_file:s0 {} \;
    echo "  TEŞHİS: $name selinux = Infinity X"
fi
# Samsung yazılım Dolby'si (libswdap) Xiaomi vendor Dolby ayar dosyasını okurken audioserver'ı çökertiyor -> devre dışı
if [[ "$name" == system && -f "$b/system/etc/stage_policy.conf" ]]; then
    sed -i -E 's/STAGE_EFFECT_DOLBY[A-Z_]*(:lazy)?/STAGE_EFFECT_NONE/g' "$b/system/etc/stage_policy.conf"
    echo "  Dolby efekt aşaması kapatıldı ($(grep -c STAGE_EFFECT_DOLBY "$b/system/etc/stage_policy.conf") kalan)"
fi
# FRP: Samsung ro.frp.pst=/dev/block/persistent bu cihazda yok; frp bölümüne yönlendirmiyoruz (dokunma kuralı) -> prop kaldır, PDB servisi başlamaz
find "$b" -maxdepth 3 -name build.prop -exec sed -i '/^ro\.frp\.pst=/d' {} +
# Ayıklama: tools/ayiklama.txt (bölüm/yol); system ağacında yol system/system/..., diğerlerinde doğrudan
ayk="$(dirname "$0")/ayiklama.txt"
if [[ -f "$ayk" ]]; then n=0
    while read -r pth; do [[ -z "$pth" ]] && continue; part=${pth%%/*}; rel=${pth#*/}; [[ "$part" == "$name" ]] || continue
        tgt="$b/$rel"; [[ "$name" == system ]] && tgt="$b/system/$rel"
        [[ -e "$tgt" ]] && { rm -rf "$tgt"; n=$((n+1)); }
    done < "$ayk"; echo "  Ayıklama: $name içinden $n uygulama kaldırıldı"
fi
# SELinux uyum kuralları (Samsung system_server <-> Xiaomi vendor); politika telefonda derlensin diye sha bozulur
if [[ "$name" == system && -z "${ONEUI_IXPOL:-}" ]]; then
    cat >> "$b/system/etc/selinux/plat_sepolicy.cil" <<'CIL'
;; oneui-port uyum
(allow system_server wifi_log_prop (property_service (set)))
(allow system_server wifi_log_prop (file (read getattr map open)))
(allow system_app logpersistd_logging_prop (property_service (set)))
(allow system_app logpersistd_logging_prop (file (read getattr map open)))
(allow vold self (netlink_socket (create bind read write getattr setopt getopt)))
(allow system_app self (netlink_kobject_uevent_socket (create bind read getattr setopt getopt)))
(allow platform_app self (netlink_kobject_uevent_socket (create bind read getattr setopt getopt)))

;; Samsung Settings reads battery health and cycle count from the onyx driver.
(allow system_app vendor_sysfs_xm_power (dir (search getattr)))
(allow system_app vendor_sysfs_xm_power (file (read open getattr)))

;; Tema tercihleri: yükseltmede yalnız preferences alt ağacı yeniden etiketlenir.
;; system_app için generic system_data_file yazma izni açılmaz.
(type xmos_overlay_prefs_file)
(roletype object_r xmos_overlay_prefs_file)
(typeattributeset file_type (xmos_overlay_prefs_file))
(typeattributeset data_file_type (xmos_overlay_prefs_file))
(typeattributeset core_data_file_type (xmos_overlay_prefs_file))
(allow init xmos_overlay_prefs_file (dir (create getattr setattr relabelto)))
(allow init xmos_overlay_prefs_file (file (getattr relabelto)))
(allow system_app xmos_overlay_prefs_file (dir (search open read getattr create write setattr add_name remove_name rename rmdir)))
(allow system_app xmos_overlay_prefs_file (file (create open read write getattr setattr lock append unlink rename map)))
(allow system_server xmos_overlay_prefs_file (dir (search open read getattr create write setattr add_name remove_name rename rmdir)))
(allow system_server xmos_overlay_prefs_file (file (create open read write getattr setattr lock append unlink rename map)))

;; Samsung abonelik kimliği özellikleri yalnız bu prefix için yazılabilir.
(type xmos_sec_subid_prop)
(roletype object_r xmos_sec_subid_prop)
(typeattributeset property_type (xmos_sec_subid_prop))
(typeattributeset system_property_type (xmos_sec_subid_prop))
(typeattributeset system_restricted_property_type (xmos_sec_subid_prop))
(allow system_app xmos_sec_subid_prop (property_service (set)))
(allow radio xmos_sec_subid_prop (property_service (set)))
(allow system_server xmos_sec_subid_prop (property_service (set)))
(allow system_app xmos_sec_subid_prop (file (getattr open read map)))
(allow radio xmos_sec_subid_prop (file (getattr open read map)))
(allow system_server xmos_sec_subid_prop (file (getattr open read map)))
;; Infinity X audioserver launcher -> system_ext/lib64/hw/ix/audioserver (ayni alan)
(allow audioserver audioserver_exec (file (execute_no_trans)))
;; AASA activity servisini bulabilsin (aksi halde baslatma zaman asimi)
(allow aasa_service_app activity_service (service_manager (find)))
;; QTI audio HAL vendor uzantisi (arama sesi icin call_state/vsid cevirisi)
(type vendor_qtiaudiohalvendorextn)
(roletype object_r vendor_qtiaudiohalvendorextn)
(type vendor_qtiaudiohalvendorextn_exec)
(roletype object_r vendor_qtiaudiohalvendorextn_exec)
(type vendor_audioserver_service)
(roletype object_r vendor_audioserver_service)
(typeattributeset domain (vendor_qtiaudiohalvendorextn))
(typeattributeset coredomain (vendor_qtiaudiohalvendorextn))
(typeattributeset file_type (vendor_qtiaudiohalvendorextn_exec))
(typeattributeset exec_type (vendor_qtiaudiohalvendorextn_exec))
(typeattributeset system_file_type (vendor_qtiaudiohalvendorextn_exec))
(typeattributeset service_manager_type (vendor_audioserver_service))
(allow init vendor_qtiaudiohalvendorextn_exec (file (read getattr map execute open)))
(allow init vendor_qtiaudiohalvendorextn (process (transition siginh rlimitinh)))
(dontaudit init vendor_qtiaudiohalvendorextn (process (noatsecure)))
(typetransition init vendor_qtiaudiohalvendorextn_exec process vendor_qtiaudiohalvendorextn)
(allow vendor_qtiaudiohalvendorextn vendor_qtiaudiohalvendorextn_exec (file (read getattr map execute open entrypoint)))
(allow vendor_qtiaudiohalvendorextn servicemanager (binder (call transfer)))
(allow servicemanager vendor_qtiaudiohalvendorextn (binder (call transfer)))
(allow servicemanager vendor_qtiaudiohalvendorextn (dir (search)))
(allow servicemanager vendor_qtiaudiohalvendorextn (file (read open)))
(allow servicemanager vendor_qtiaudiohalvendorextn (process (getattr)))
(allow vendor_qtiaudiohalvendorextn vendor_audioserver_service (service_manager (add find)))
(allow vendor_qtiaudiohalvendorextn audioserver_service (service_manager (add find)))
(allow audioserver vendor_audioserver_service (service_manager (find)))
(allow audioserver vendor_qtiaudiohalvendorextn (binder (call transfer)))
(allow vendor_qtiaudiohalvendorextn audioserver (binder (call transfer)))
(allow audioserver vendor_qtiaudiohalvendorextn (fd (use)))
;; Kablosuz DeX / Smart View (remotedisplay): soket hatasi dontaudit ile sessiz;
;; servis kendi uid'siyle (oem_5386) serbest modda. Diger tarafin binder/fd izinleri:
(typepermissive remotedisplay)
(typeattributeset netdomain (remotedisplay))
(allow surfaceflinger remotedisplay (binder (call transfer)))
(allow surfaceflinger remotedisplay (fd (use)))
(allow system_server remotedisplay (binder (call transfer)))
(allow system_server remotedisplay (fd (use)))
(allow mediacodec remotedisplay (binder (call transfer)))
(allow mediacodec remotedisplay (fd (use)))
(allow mediaswcodec remotedisplay (binder (call transfer)))
(allow mediaswcodec remotedisplay (fd (use)))
CIL
    printf '\n/data/overlays/preferences(/.*)? u:object_r:xmos_overlay_prefs_file:s0\n' >> "$b/system/etc/selinux/plat_file_contexts"
    printf '\npersist.sys.sec_subid u:object_r:xmos_sec_subid_prop:s0 prefix string\npersist.sys.sec_operator u:object_r:xmos_sec_subid_prop:s0 prefix string\npersist.sys.omc. u:object_r:xmos_sec_subid_prop:s0 prefix string\n' >> "$b/system/etc/selinux/plat_property_contexts"
    echo "uyum-$(date +%s)" > "$b/system/etc/selinux/plat_sepolicy_and_mapping.sha256"; echo "  SELinux uyum kuralları eklendi"
    # Eski konteyner yamasındaki services.jar xmos.guest.* prop'u yazıyor -> system_server'ın yazabildiği tipe bağla
    printf 'xmos.guest. u:object_r:system_prop:s0\n' >> "$b/system/etc/selinux/plat_property_contexts"
    # Samsung OEM UID'leri (5000-5999, bionic adı oem_N): Samsung vendor seapp kuralları yok -> setcontext çöküyor
    # fabric_crypto: Samsung'a özel Fkeymaster yok -> sürekli abort; servisi kaldır
    rm -f "$b/system/etc/init/fabric_crypto.rc"
    printf 'user=oem_* seinfo=platform domain=system_app type=system_app_data_file\n' >> "$b/system/etc/selinux/plat_seapp_contexts"
fi
# Teşhis blokları (IXPOL olsun olmasın): system selinux dizini
if [[ "$name" == system ]]; then
    d="$b/system/etc/selinux"
    if [[ "$name" == system && -n "${ONEUI_FORCECOMPILE:-}" ]]; then
        echo "zorla-derle-$(date +%s)" > "$d/plat_sepolicy_and_mapping.sha256"; echo "  TEŞHİS: precompiled devre dışı (telefonda derlenecek)"
    fi
    if [[ "$name" == system && -n "${ONEUI_XMLOG:-}" ]]; then
        # Teşhis: permissive xmlog alanı + logcat kopyası -> /metadata/xmlog*.txt
        cat >> "$d/plat_sepolicy.cil" <<'CILEOF'
(type xmlog)
(roletype object_r xmlog)
(typeattributeset domain (xmlog))
(type xmlog_exec)
(roletype object_r xmlog_exec)
(typeattributeset file_type (xmlog_exec))
(typeattributeset exec_type (xmlog_exec))
(typeattributeset system_file_type (xmlog_exec))
(typepermissive xmlog)
(allow init xmlog_exec (file (read getattr map execute open)))
(allow init xmlog (process (transition)))
(allow xmlog xmlog_exec (file (entrypoint read getattr map execute open)))
(typetransition init xmlog_exec process xmlog)
CILEOF
        echo "xmlog-teshis-$(date +%s)" > "$d/plat_sepolicy_and_mapping.sha256"   # precompiled'ı devre dışı: cihazda derlensin
        cp "$b/system/bin/logcat" "$b/system/bin/xmlogcat"
        setfattr -n security.selinux -v u:object_r:xmlog_exec:s0 "$b/system/bin/xmlogcat"
        chmod 755 "$b/system/bin/xmlogcat"
        cat > "$b/system/etc/init/xmlog.rc" <<'RCEOF'
service xmlog /system/bin/xmlogcat -b main,system,crash,kernel -v threadtime -f /metadata/xmlog.txt -r 4096 -n 3 *:I DMABUFHEAPS:S audioadsprpcd:S libc:E spf-core-platform:S gpr_send_pkt:S ProcStatsManager:S IPCThreadState:S JavaBinder:S SystemPropPoker:S ActivityThread:S RestrictionPolicy:S SecContentProvider:S servicemanager:S
    user root
    group root log
    seclabel u:r:xmlog:s0
    disabled

on post-fs
    start xmlog

service xmlogd /system/bin/xmlogcat -b main,system,crash,kernel -v threadtime -f /data/xmlog/xmlog.txt -r 4096 -n 4 *:I DMABUFHEAPS:S audioadsprpcd:S libc:E spf-core-platform:S gpr_send_pkt:S ProcStatsManager:S IPCThreadState:S JavaBinder:S SystemPropPoker:S ActivityThread:S RestrictionPolicy:S SecContentProvider:S servicemanager:S
    user root
    group root log
    seclabel u:r:xmlog:s0
    disabled

on post-fs-data
    mkdir /data/xmlog 0700 root root
    start xmlogd

on property:sys.usb.config=*
    write /data/xmlog/usb_cfg_${sys.usb.config} "${sys.usb.state:-?} adbd=${init.svc.adbd:-?} p=${persist.sys.usb.config:-?}"

on property:sys.usb.state=*
    write /data/xmlog/usb_state_${sys.usb.state} "${sys.usb.config:-?} adbd=${init.svc.adbd:-?} p=${persist.sys.usb.config:-?}"

on property:sys.system_server.start_count=3
    setprop sys.powerctl reboot,recovery
RCEOF
        chmod 644 "$b/system/etc/init/xmlog.rc"; setfattr -n security.selinux -v u:object_r:system_file:s0 "$b/system/etc/init/xmlog.rc"
        echo "  TEŞHİS: xmlog (logcat -> /metadata/xmlog.txt)"
    fi
fi
# TEŞHİS (ONEUI_IXVOLD=1): Samsung vold metadata anahtarını üretemiyor -> AOSP (Infinity X) vold.
if [[ -n "${ONEUI_IXVOLD:-}" && "$name" == system ]]; then
    if [[ -z "${ONEUI_SAMVOLD:-}" ]]; then replace vold_infinityx system/bin/vold; replace vdc_infinityx system/bin/vdc; else echo "  TEŞHİS: vold/vdc = Samsung"; fi
    replace keystore2_infinityx system/bin/keystore2
    [[ -n "${ONEUI_IXSECILC:-}" ]] && replace secilc_infinityx system/bin/secilc && echo "  TEŞHİS: secilc = Infinity X"
    replace init.usb.rc_infinityx system/etc/init/hw/init.usb.rc
    replace init.usb.configfs.rc_infinityx system/etc/init/hw/init.usb.configfs.rc
    echo "  TEŞHİS: vold = Infinity X"
fi
echo "rom_bake: $name tamam"

# Etiket onarımı: sed -i / yeni dosyalar security.selinux xattr'ını kaybeder -> orijinal ağaçtaki etiketi geri yaz
python3 - "$b" "$name" <<'PY'
import os, sys
b, name = sys.argv[1], sys.argv[2]
src = os.path.join(os.path.dirname(b.rstrip('/')), name)
n = 0
for root, dirs, files in os.walk(b):
    for f in dirs + files:
        p = os.path.join(root, f)
        if os.path.islink(p): continue
        try: os.getxattr(p, 'security.selinux'); continue
        except OSError: pass
        lab = b'u:object_r:system_file:s0'
        o = os.path.join(src, os.path.relpath(p, b))
        try: lab = os.getxattr(o, 'security.selinux')
        except OSError: pass
        os.setxattr(p, 'security.selinux', lab); n += 1
print(f"  etiket onarımı: {n} dosya")
PY
