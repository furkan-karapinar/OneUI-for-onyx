# Girdiler, indirme kaynakları ve dosya yerleşimi

## Donör seçimi

| Girdi | Projede kullanılan kimlik | Nereden başlanır |
| --- | --- | --- |
| Xiaomi/Qualcomm altyapısı | POCO F7 Global, onyx, Infinity X 3.12, Android 16 | [Infinity X onyx indirme sayfası](https://projectinfinity-x.com/downloads/onyx) |
| Samsung kullanıcı alanı | SM-S911B EUX, One UI 8, S911BXXS9EZCI | Aşağıdaki tam paket kimliği ve indirme sayfası |
| SDK ve NDK | API 36, Build Tools 36.0.0, NDK 28.2.13676358 | [Android Developers](https://developer.android.com/studio) |
| Smali araçları | smali ve baksmali 2.5.2 | [Orijinal smali projesi](https://github.com/JesusFreke/smali) |
| EROFS araçları | Metadata koruyan Linux derlemesi | Dağıtım paketi veya [erofs-utils kaynağı](https://github.com/erofs/erofs-utils) |

## Kesin arşivler

| Rol | Kullanılan dosya |
| --- | --- |
| Infinity X tabanı | Project_Infinity-X-3.12-onyx-22.08.2026-GAPPS-OFFICIAL.zip |
| Samsung donörü | SAMFW.COM_SM-S911B_EUX_S911BXXS9EZCI_fac.zip |

Samsung paketi Galaxy S23 SM-S911B için EUX Avrupa paketidir.
AP/PDA S911BXXS9EZCI, CSC S911BOXM9EZCI ve CSC ailesi OXM'dir.
Yerel arşivde AP ve CSC tar dosya adlarıyla doğrulandı.
Kullanılan One UI sürümü 8, Android sürümü 16'dır.

Infinity X tabanı onyx için 3.12 OFFICIAL GAPPS Android 16 sürümüdür.
Arşiv tarihi 22 Ağustos 2026'dır. Build-property kaydında
BP4A.251205.006, incremental 1787418908 ve güvenlik yaması
2026-08-01 bulunur. "En son Android 16" yerine bu sabit kimliği kullanın.

İndirme girişleri

- [Infinity X tam arşiv](https://sourceforge.net/projects/infinity-x/files/onyx/16/gapps/Project_Infinity-X-3.12-onyx-22.08.2026-GAPPS-OFFICIAL.zip/download)
- [Infinity X Android 16 onyx dosya listesi](https://sourceforge.net/projects/infinity-x/files/onyx/16/gapps/)
- [Samsung SM-S911B EUX S911BXXS9EZCI sayfası](https://samfw.com/firmware/SM-S911B/EUX/S911BXXS9EZCI)

Samsung bağlantısı üçüncü taraf dağıtım sayfasıdır.
Doğrudan ZIP bağlantısı kaydedilmedi. Site etkileşimli indirme isteyebilir.
Depo bu firmware dosyalarını barındırmaz.
Samsung Open Source portalını son kullanıcı firmware arşiviyle
aynı şey olarak değerlendirmeyin.

[firmware-lock.json](firmware-lock.json) özgün yerel ZIP dosyalarının
boyut ve SHA-256 değerlerini içerir.
İndirme sayfasının aynı dosya adını göstermesi hash eşitliğini kanıtlamaz.
İndirdikten sonra dosyaları local/downloads altında belirtilen adlarıyla tutun.

```sh
python tools/preflight.py archives --root local/downloads
```

Bu komut hiçbir firmware'i çalıştırmaz, çıkartmaz veya telefona yazmaz.
Eksik ya da hash'i farklı arşivi bildirir.
Açılan imajları da daha sonra reference-inputs.json ile ayrı doğrulayın.

## Yerel klasör düzeni

```text
OneUI-for-onyx/
  .venv/
  local/
    downloads/        özgün firmware arşivleri
    inputs/           çıkarılmış ve adlandırılmış imajlar
    stage/            hazırlanmış APK/JAR/SO/XML ve yardımcı dosyalar
    work/             patcher çalışma çıktıları
  out/
    rom/images/       tarihli imaj adayları
  docs/
    reference-inputs.json
    reference-stage-manifest.json
```

İmaj üretim ağacı ayrıca Linux diskinde tutulur. Örneğin
ONEUI_WORK=/home/developer/oneui-work.
Root ile çalışan betiğe verilen home yolunu açıkça belirtin.
sudo sonrasında HOME değerinin değişmesi yanlış kaynak ağacının
kullanılmasına neden olabilir.

## Referans hash dosyaları

[reference-inputs.json](reference-inputs.json) geliştirme çalışma alanında
bulunan dokuz önemli dosyanın boyutunu ve SHA-256 değerini içerir.
Firmware ZIP dosyasının hash'i ile ZIP'ten çıkarılan system.img hash'i
aynı değildir. Bu manifestteki değerler belirtilen çıkarılmış dosyalara
ve ara çıktılara aittir.

```sh
python tools/preflight.py inputs --root .
```

Komut dosyaları manifestteki suggested_path yollarında arar. Eksik veya
farklı hash'li dosya olursa INCOMPLETE sonucuyla durur.
Runtime services ve power RRO gibi girdiler indirilmiş özgün firmware
değildir, proje çıktılarıdır. Bunlar firmware indirilince kendiliğinden
oluşmaz.

[reference-stage-manifest.json](reference-stage-manifest.json) tarihsel
stage-reconciled ağacının 212 dosyalık envanteridir. Bu sayı scriptle
kontrol edilebilir. İsteğe bağlı deney girdilerini de içerir.
Dolayısıyla bu dosya bütün girdilerin aynı derlemede kullanılacağı anlamına
gelmez ve tek başına günlük adayın build tarifi değildir.

```sh
python tools/preflight.py stage --stage local/stage
```

## Donörden doğrudan çıkarılan önemli dosyalar

| Stage yolu veya grubu | Donördeki kaynak | İşlem |
| --- | --- | --- |
| host/system_ext/priv-app/ims/ims.apk | Infinity X system_ext | Aynı yapıyı koruyarak çıkar |
| host/system_ext/lib64/libimscamera_jni.so | Infinity X system_ext | Çıkar |
| host/system_ext/lib64/libimsmedia_jni.so | Infinity X system_ext | Çıkar |
| host/system_ext/framework/qti-telephony-utils.jar | Infinity X system_ext | Çıkar |
| host/system_ext/framework/qti-telephony-hidl-wrapper.jar | Infinity X system_ext | Çıkar |
| host/system_ext/etc/permissions/qti_telephony_utils.xml | Infinity X system_ext | Çıkar |
| host/system_ext/etc/permissions/qti_telephony_hidl_wrapper.xml | Infinity X system_ext | Çıkar |
| host/product/framework/ims-ext-common.jar | Infinity X product | Çıkar |
| host/product/etc/permissions/ims_ext_common.xml | Infinity X product | Çıkar |
| keystore2_infinityx | Infinity X system/bin/keystore2 | Çıkar ve stage adını kullan |
| secilc_infinityx | Infinity X system/bin/secilc | Çıkar ve yeniden adlandır |
| vold_infinityx, vdc_infinityx | Infinity X system/bin | Seçilen profile göre gerekebilir |
| init.usb.rc_infinityx | Infinity X system/etc/init/hw/init.usb.rc | Çıkar |
| init.usb.configfs.rc_infinityx | Infinity X system/etc/init/hw/init.usb.configfs.rc | Çıkar |
| ixCarrierConfig.apk | Infinity X CarrierConfig paketi | Gerçek paket yolunu çıkarılmış ağaçta doğrula |
| ix_bt.capex | Infinity X Bluetooth APEX paketi | Başarısız deney girdisi, günlük profile ekleme |

## Projede üretilen önemli dosyalar

| Çıktı | Kaynak ve araç | Yeniden üretim durumu |
| --- | --- | --- |
| services_patched.jar | Samsung services.jar ve patch_services.py | Kaynak var, tüm tarihsel seçimlerin tarifi tamamlanmalı |
| Son runtime services.jar | Önceki başarılı services, active-stream, NFC ve clock yamaları | Tek başına stock dosyaya clock patch uygulanmaz |
| framework_patched.jar | Samsung framework.jar ve patch_framework.py | Temel kaynak var |
| ixaudio/trial.jar | Framework üzerine sonraki ses/DeX düzenlemeleri | Ek üretim zinciri tamamlanmalı |
| telephony-common_patched.jar | Samsung JAR ve patch_telephony.py | Kaynak var, SIM kapasite son durumunu doğrula |
| libvibratorservice_xmos.so | Samsung SO ve tools/patch_vibratorservice.py | Kaynak var, ELF düzeni doğrulanmalı |
| libedmnativehelper_xmos.so | Samsung SO ve xmos/patch_edm.py | Kaynak var |
| SecSettings_xmos.apk | Samsung SecSettings.apk | Bütün APK üretim ve imza-blok zinciri tamamlanmalı |
| SystemUI_xmos.apk | Samsung SystemUI.apk | Fener değişikliği için tam üretici henüz yok |
| libinputreader_xmos.so | Samsung libinputreader.so | DeX isim eşleme yamasının üreticisi eksik |
| surfaceflinger_patched | Samsung surfaceflinger | Tam üretim tarifi eksik |
| libaudio*_xmos.so | Samsung istemci/Infinity X ses uyarlaması | Tam eşleşen set ve üretim zinciri gerekli |
| ixaudio/launch | Ayrı Infinity X audioserver çalıştırıcısı | Kaynak/derleme zinciri eksik |
| ixaudio/hw/ix/* | Infinity X audioserver ve bağımlılıkları | Envanterdeki dosyaların bütünü gerekir |
| ixaudio/extn/* | Infinity X vendor extension ve init tarifi | Aynı donörden çıkarılmalı |
| plat_sepolicy_xmos.cil | Birleştirilmiş politika ve yama kuralları | Son politika zinciri tamamlanmalı |
| OnyxPower.apk | Global onyx FrameworkOverlayOnyxGL.apk ve oneui_onyx_power/build.py | Kaynak var, SDK yolu taşınabilir hale getirildi, Linux uçtan uca denemesi açık |
| sec_touchpad | tools/oneui_dex_touchpad/sec_touchpad.c | NDK ile derlenebilir, hash koruması gözden geçirilmeli |
| XmosDt2w.apk | tools/xmos_dt2w altındaki Java ve manifest | Kaynaklar var, paketleme otomasyonu eksik |
| XmosNfcOverlay.apk | tools/xmos_nfc_rro kaynakları | Kaynaklar var, paketleme otomasyonu eksik |
| XmosImsOverlay.apk | IMS kaynak overlay'i | Tam üretim tarifi eksik |

Diğer dosyaların kesin adları, boyutları ve referans hash'leri JSON envanterindedir.
Dosya adını uygun hale getirmek veya rastgele bir APK'yı yeniden adlandırmak
hash uyuşmazlığını çözmez.
