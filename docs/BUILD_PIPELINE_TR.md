# Çıkarma, patch üretme ve imaj hazırlama

Bu belge yalnızca yerel dosya üretimini anlatır. Cihaza bölüm yazma, bootloader
değiştirme, recovery işlemi veya veri biçimlendirme komutu içermez.

## A. Samsung imajlarını çıkarma

oneui_extract.py bir firmware ZIP'i, AP tar.md5, super.img.lz4 veya sparse/raw
super.img okuyabilir. Yalnız system, system_ext ve product çıktıları hedeflenir.

```sh
. .venv/bin/activate
python xmos/oneui_extract.py local/downloads/samsung-firmware.zip local/extracted-samsung system system_ext product --sha
```

Dosya adının samsung-firmware.zip olması gerekmez. Kendi gerçek dosya
yolunuzu verin. Çıktı imajlarını inceleyip kendi hash kaydınızı oluşturun.
Referans kontrolü için doğru dosyayı suggested_path adlarına kopyalayın.

```sh
cp local/extracted-samsung/system.img local/inputs/samsung-system.img
cp local/extracted-samsung/system_ext.img local/inputs/samsung-system_ext.img
cp local/extracted-samsung/product.img local/inputs/samsung-product.img
sha256sum local/inputs/samsung-*.img > local/samsung-images.sha256
```

Patcher'lar belirli build ve ikili düzenler için yazıldı. Samsung model/build
ve referans hash uyuşmuyorsa doğrudan devam etmek yerine uyarlama işi açın.

## B. Infinity X OTA içinden dosya çıkarma

payload_extract.py yalnızca desteklediği full-OTA operasyonlarını işler.
REPLACE, REPLACE_BZ, REPLACE_XZ ve ZERO desteği vardır. Incremental OTA'nın
bütün operasyonlarını uygulayan genel bir çıkarıcı değildir.

```sh
python tools/payload_extract.py local/downloads/infinityx-onyx-full-ota.zip system local/inputs/infinity-system.img
python tools/payload_extract.py local/downloads/infinityx-onyx-full-ota.zip system_ext local/inputs/infinity-system_ext.img
python tools/payload_extract.py local/downloads/infinityx-onyx-full-ota.zip vendor local/inputs/infinity-vendor.img
sha256sum local/inputs/infinity-*.img > local/infinity-images.sha256
```

İhtiyacınız olan product dosyasını da aynı çıkarıcıyla ayrı elde edebilirsiniz.
Örnekte boot, init_boot, modem veya recovery çıkarma/değiştirme işlemi yoktur.

Çıktı EROFS olmayabilir. Bu çalışmanın bazı Infinity X system/system_ext
kopyaları ext ailesi dosya sistemidir. Ext imajını unpack.sh betiğine
EROFS gibi vermeyin. Önce file veya dosya sistemi imzasıyla formatını
belirleyin. Uyumlu bir ext okuyucusuyla salt okunur çıkarma yapın.
Ext metadata çıkarma yolu bu depoda henüz tam otomatik değildir.

## C. EROFS ağacı ve metadata

unpack.sh root olarak çalışır, hedef çıkarma klasörünü temizler.
ONEUI_WORK için sadece bu projeye ayrılmış yeni bir dizin seçin.
Elinizdeki tek firmware kopyasını veya kullanıcı klasörünü bu yol olarak vermeyin.

```sh
export ONEUI_WORK="$HOME/oneui-work"
sudo env ONEUI_WORK="$ONEUI_WORK" bash tools/unpack.sh system "$PWD/local/inputs/samsung-system.img"
sudo env ONEUI_WORK="$ONEUI_WORK" bash tools/unpack.sh system_ext "$PWD/local/inputs/samsung-system_ext.img"
sudo env ONEUI_WORK="$ONEUI_WORK" bash tools/unpack.sh product "$PWD/local/inputs/samsung-product.img"
```

Her bölüm için tree ve meta altında fs_config/file_contexts oluşur.
System imajında gerçek dosyalar tree içindeki system alt dizininde olabilir.
Product ve system_ext imajlarında kök düzeni farklıdır. Betiklerin beklediği
düzeni koruyun.

```sh
sudo python tools/meta_check.py "$ONEUI_WORK/meta" system --root "$ONEUI_WORK/system"
```

Özellikle uid/gid, mode, symlink hedefleri, security.selinux ve
security.capability kontrol edilmelidir. Yalnız dosya isimlerinin eşleşmesi
yeterli değildir.

Android üzerindeki bir fsck.erofs --xattrs seçeneğini listelediği halde
setxattr aşamasında EOPNOTSUPP döndürebilir. Bu projede böyle bir durum
gözlendi. Seçenek yardımda var diye metadata korunmuş kabul etmeyin.
Önce küçük bir örnek üzerinde etiket ve capability korumasını doğrulayın.

## D. Patcher çalışma şekli

Önce sınıf ve yöntemleri inceleyin

```sh
python xmos/dextool.py methods local/work/services-base.jar AutomaticBrightnessController
python xmos/dextool.py dump local/work/services-base.jar 'Lcom/android/server/display/AutomaticBrightnessController;' onSensorChangedInternal
```

Her patch için ayrı çalışma ve çıktı yolu kullanın. Girdi dosyasının üstüne
yazmayın. Yama öncesi ve sonrası hash kaydedin.

Temel services ve framework patcher'larının kaynakları var, fakat bütün
tarihsel --skip seçimleri ve son aşama birleşimi yeniden üretim boşluğudur.
Aşağıdaki komutlar ilgili aracın argüman düzenini gösterir. Uyumlu base
dosyası ve test planı olmadan bir üretim zinciri sayılmazlar.

```sh
python xmos/patch_services.py --active-stream-only local/work/services-base.jar local/work/active-stream local/stage/services-audio.jar
python xmos/patch_nfc_startup_trial.py local/work/services-supported-nfc-base.jar local/work/services-nfc.jar
python xmos/patch_brightness_clock.py local/work/services-supported-clock-base.jar local/work/services-clock.jar
python xmos/patch_telephony.py local/work/telephony-common-stock.jar local/work/telephony local/stage/telephony-common_patched.jar
python tools/patch_vibratorservice.py local/work/libvibratorservice-stock.so local/stage/libvibratorservice_xmos.so
python xmos/patch_edm.py local/work/libedmnativehelper-stock.so local/stage/libedmnativehelper_xmos.so
```

Clock patch tam olarak beklenen yöntem düzenini ve komutları arar.
NFC patch daha önce eklenmiş isXmosNfcPackage yöntemini bekler.
Dolayısıyla bu iki patch'i birbirinden bağımsız stok JAR'a uygulamaya çalışmayın.
Başarısız assertion veya Unsupported input, doğrulamanın devreye girdiğini
gösterir. Assertion'ı kaldırmak bir uyarlama yöntemi değildir.

tools/patch_vibratorservice.py nm ve llvm-objdump çağırır.
Bu araçların ARM64 ELF okuyabildiğini doğrulayın.
ARM64 BTI girişleri korunmalıdır.

## E. DeX sanal touchpad

```sh
export NDK="$ANDROID_HOME/ndk/28.2.13676358"
"$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android35-clang" -O2 tools/oneui_dex_touchpad/sec_touchpad.c -o local/stage/sec_touchpad
sha256sum local/stage/sec_touchpad
```

Bu komut derleme örneğidir. Yeni compiler/flag kombinasyonu tarihsel helper'ın
hash'ini üretmek zorunda değildir. Module scriptleri bilinen hash'i kontrol
ettiği için başka hash'li helper'ı sessizce kabul etmez.
Kaynağı ve davranışı doğrulayıp test ettikten sonra guard ve manifest
birlikte güncellenmelidir.

Destek ZIP'i üreticisi

```sh
python tools/package_daily_support.py local/stage/sec_touchpad out/oneui_daily_support.zip
```

Bu araç yalnızca test edilen helper hash'ini kabul eder.
Farklı derlemede durması beklenen davranıştır.
ZIP'in üretilmesi bu birleşik modülün cihazda doğrulandığı anlamına gelmez.

## F. Pil profili ve overlay'ler

Global model için FrameworkOverlayOnyxGL.apk içinden power_profile.xml
kullanılır. Diğer onyx overlay'i 7550 mAh içerebilir.
Global 6500 mAh dosyasını hash kontrolüyle seçin.
oneui_onyx_power/build.py ANDROID_HOME veya ANDROID_SDK_ROOT üzerinden SDK bulur. Bu kaynak güncellemesinin Linux uçtan uca denemesi henüz yapılmadı.

Builder örneği

```sh
python tools/oneui_onyx_power/build.py local/inputs/FrameworkOverlayOnyxGL.apk local/work/power-rro
```

SDK araç sürümlerini kontrol edin ve üretilen binary XML'i
özgün Global girdisiyle karşılaştırın. Aynı anda Samsung overlay paketinin
tamamını kaldırmayın. O pakette başka ekran ve kaynak ayarları da vardır.

NFC RRO ve DT2W uygulamasının kaynakları tools/xmos_nfc_rro ve
tools/xmos_dt2w altındadır. aapt2, javac, d8, zipalign ve apksigner
gerektirir. Tam otomatik paketleme komutları henüz eklenmemiştir.
Yerel test anahtarınızı Git'e koymayın. Samsung paylaşılan UID isteyen
bir APK'yı rastgele anahtarla imzalayıp aynı paket gibi kurmaya çalışmayın.

Builder test imzası için ~/.android/debug.keystore bekler. Henüz yoksa sadece
yerel geliştirme amacıyla oluşturun. Mevcut anahtarın üstüne yazmayın.

```sh
mkdir -p "$HOME/.android"
if [ ! -f "$HOME/.android/debug.keystore" ]; then
  keytool -genkeypair -keystore "$HOME/.android/debug.keystore" -storepass android -keypass android -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 3650 -dname "CN=Android Debug,O=Android,C=US"
fi
```

Bu standart debug anahtarı üretim imzası değildir. Private key dosyası Git'e
girmez ve Samsung platform anahtarının yerine geçmez.

## G. Hazırlanmış stage'i doğrulama

```sh
python tools/preflight.py stage --stage local/stage
```

Bu kontrol tarihsel envanterle tam eşleşmeyi sınar.
Yeni bir patch üretildiğinde eski hash'le eşleşmemesi normaldir.
Yeni girdi için ayrı manifest ve test sonucu oluşturun.
Eski manifestteki değeri açıklamasız değiştirmeyin.

rom_bake.sh doğrudan çağrılan bütün replace/add girdilerini bekler.
ixaudio/hw/ix altındaki döngüyle seçilen dosyalar da gereklidir.
Yalnızca birkaç JAR dosyasını stage'e koymak yeterli olmaz.

## H. Yerel imaj paketleme

Stage boşlukları kapatıldıktan ve yeni girdi manifesti oluşturulduktan sonra
örnek iskelet

```sh
export ONEUI_WORK="$HOME/oneui-work"
export ONEUI_STAGE="$PWD/local/stage"
export ONEUI_OUT="$PWD/out/rom/images"
export ONEUI_BAKE="$PWD/tools/rom_bake.sh"
sudo env ONEUI_WORK="$ONEUI_WORK" ONEUI_STAGE="$ONEUI_STAGE" ONEUI_OUT="$ONEUI_OUT" ONEUI_BAKE="$ONEUI_BAKE" bash tools/repack_all.sh
```

Bu komut eksik hazırlık aşamalarını tamamlamaz ve eski geliştirme telefonundaki
bütün ayarları otomatik olarak yeniden üretmez. İlgili encryption/vold/secilc
profilinin seçilmesi ayrıca gereklidir. Bu belgedeki komut varsayılan profili
gösterir, test telefonundaki özgün bayrak setinin yerine geçmez.

ONEUI_IXBT deneyi günlük profile eklenmemelidir. Infinity X Bluetooth APEX'ini
doğrudan değiştirme denemesi başarısız oldu. ONEUI_IXPOL, ONEUI_FORCECOMPILE ve
ONEUI_XMLOG gibi teşhis bayraklarını gerekçesiz açmayın.

repack_all.sh yalnızca system, product ve system_ext bölümlerini yönetir.
Vendor ses XML'i ve HWC build.prop değişikliğini ayrı, metadata koruyan
vendor ağacında hazırlamak gerekir. Bu depoda henüz genel vendor paketleyicisi
yoktur.

## I. Çıktı kabulü

Yeni imajlar YYYY-MM-DD_HH-MM_SS_ad klasöründe tutulur.
Önceki paketlerin üstüne yazılmaz.
.incomplete işareti hata veya yarım aktarımda kalır.
Tamamlanınca SHA256SUMS yazılır.

```sh
fsck.erofs /path/to/candidate/system.img
fsck.erofs /path/to/candidate/vendor.img
fsck.erofs /path/to/candidate/product.img
fsck.erofs /path/to/candidate/system_ext.img
cd /path/to/candidate
sha256sum -c SHA256SUMS
```

size_check.py eski çalışma alanındaki sabit dynamic-partition bütçesine
göre toplam boyut kontrolü yapar. Başka bir kurulumda geçerli kabul etmeyin.
Önce kendi adayınızın doğru bütçesini ve seçilmiş dört imajını belirleyin.

Dosya sistemi kontrolü, hash eşleşmesi ve boyut kontrolü cihaz açılış testi
yerine geçmez. Günlük kullanım kabulü için TEST_MATRIX_TR.md gereklidir.
