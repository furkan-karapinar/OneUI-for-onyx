# Girdiler, indirme kaynakları ve dosya yerleşimi

## Donör seçimi

| Girdi | Projede kullanılan kimlik | Nereden başlanır |
| --- | --- | --- |
| Xiaomi/Qualcomm altyapısı | POCO F7 Global, onyx, Infinity X 3.12, Android 16 | [Infinity X onyx indirme sayfası](https://projectinfinity-x.com/downloads/onyx) |
| Samsung kullanıcı alanı | SM-S911B, One UI 8, S911BXXS9EZCI | Aynı model ve build'in yasal olarak edinilmiş firmware paketi |
| SDK ve NDK | API 36, Build Tools 36.0.0, NDK 28.2.13676358 | [Android Developers](https://developer.android.com/studio) |
| Smali araçları | smali ve baksmali 2.5.2 | [Orijinal smali projesi](https://github.com/JesusFreke/smali) |
| EROFS araçları | Metadata koruyan Linux derlemesi | Dağıtım paketi veya [erofs-utils kaynağı](https://github.com/erofs/erofs-utils) |

Infinity X'in sayfası dinamik içerik sunuyor. Tam olarak bu çalışmada kullanılan
3.12 onyx arşivinin kalıcı, doğrulanmış doğrudan indirme URL'si elde değil.
Bir GSI veya başka cihazın 3.12 sürümü aynı girdi değildir.
Resmi sayfada yalnızca yeni sürüm bulunuyorsa bunu eski dosyanın yerine
sessizce kullanmayın.

Samsung donörünün tam arşivi için de doğrulanmış doğrudan URL kaydı yoktur.
Bu kılavuz üçüncü taraf bir firmware aynasını doğrulanmış kaynak gibi sunmaz.
Samsung Open Source portalı ile son kullanıcı firmware arşivini aynı şey
olarak değerlendirmeyin. Başka bir S23 varyantını bu patcher'lara aynı
dosyaymış gibi vermeyin.

Bu iki eksik URL gerçek bir yeniden üretim boşluğudur. Katkı sağlayan kişi
dosyayı temin ettiğinde kaynak URL'si, build kimliği, boyut ve SHA-256'yı
birlikte kaydetmelidir. Arşivleri veya özel anahtarları Git'e eklemeyin.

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
