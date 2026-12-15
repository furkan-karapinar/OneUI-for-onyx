# Projeyi kaldığı yerden devralma

## Çalışma yöntemi

Port, Samsung One UI 8 kullanıcı alanını Infinity X 3.12 cihaz ve vendor
ağacına ekler. Infinity X çekirdeği, vendor tarafı, boot zinciri, recovery
ve modem/RIL yerinde kalır. Port, üç kullanıcı bölümünü (`system`,
`system_ext`, `product`) uyarlanmış Samsung içeriğiyle değiştirir, eşleşen
istemci kitaplıklarını ve küçük bir özellik seti ekler ve SELinux enforcing
hedefini kapatma değil koruma olarak tutar.

Proje geçmişinde iki çalışma aşaması vardır:

1. **ROM aşaması (güncel).** Yamalı içerik çevrimdışı üretilen EROFS
   imajlarına pişirilir ve dinamik bölümlere fastbootd ile yazılır.
   Çalışma anı denemeleri ayrı KernelSU destek modülleri taşır; modülsüz
   aday düzeltmeleri doğrudan imajlara gömer.
2. **Takeover aşaması (tarihsel).** One UI, çalışan Infinity X sunucusunun
   üstünde, cihazın kendi veri bölümünden aşamalandırılıyordu; bu hızlı
   iterasyon ve düz reboot ile geri dönüş sağladı. Betikleri özel çalışma
   kopyasındadır ve bu depoda yer almaz; o aşamada kanıtlanan düzeltmeler
   yama kaynaklarına ve ROM aşamasına işlendi.

## Mimari

| Katman | Kullanılan taraf | Uyarlama yaklaşımı |
| --- | --- | --- |
| Cihaz ve vendor temeli | Infinity X onyx | Donanıma uygun Qualcomm/Xiaomi servisleri korunur |
| Android arayüzü | Samsung One UI 8 SM-S911B | Framework, SystemUI ve Settings uyarlanır |
| Ses | Samsung istemciler ve Infinity X ses sunucusu/HAL | Eşleşen istemci dönüşüm kitaplıkları ve vendor extension |
| Mobil ağ | Infinity X Qualcomm modem/RIL | Samsung Seh SIM yolundan standart Android radio.sim yoluna dönüş |
| NFC | NXP vendor ve standart Android NFC | Samsung OEM extension beklentisinin kaldırılması |
| Parlaklık | Samsung hedef hesabı ve Xiaomi Composer | HWC doğrudan backlight yolu |
| DeX kontrolü | Samsung SystemUI/InputReader | onyx dokunma adı eşlemesi ve sanal sec_touchpad |
| Pil bilgisi | Xiaomi sysfs | Dar okuma izni ve Samsung Settings uyarlaması |
| Tüketim hesabı | Android power_profile | Global onyx 6500 mAh, 2+3+2+1 profilinin seçilmesi |
| QESD | Qualcomm vendor istemcisi | Infinity X sistem hizmetine bağlama, üretim entegrasyonu açık |

Bu çalışma Samsung telefonun bütün donanım özelliklerini yazılımla onyx'e
eklemez. Telefoto kamera, eSIM veya doğal kablolu görüntü çıkışı gibi
donanım farkları ayrıca değerlendirilmelidir.

## Son doğrulanan düzeltmeler

- Medya, bildirim, zil ve sistem sesi için eski cızırtı sorunu giderildi.
  Infinity X audioserver ve eşleşen istemci kitaplıkları birlikte gerekli.
- Ahize, hoparlör ve Bluetooth üzerinden iki yönlü çağrı sesi doğrulandı.
- Bluetooth bağlantı sonrası ses yönlendirmesi, otomatik yeniden bağlanma
  ve ses seviyesi test edildi.
- Tarayıcıdaki medya kontrolü ile gerçek Android MediaSession sahibi
  uygulamanın kontrolü aynı test değildir.
- İnternet kesintisinde restricted_networking_mode=1 ve UID kısıtlamaları
  bulundu. Bu ayar düzeltilince Wi-Fi ve LTE erişimi doğrulandı.
- SIM kişileri için doğru slotun sim2_db_ready işareti ve Samsung Contacts
  yeniden yüklenmesi gerekliydi. Sadece RIL initPB özelliği yeterli değildi.
- NFC hizmeti açık ve daha önce fiziksel etiket okunabildi.
- DeX sanal fare aygıtı oluşturulunca imleç, dokunma ve iki parmak
  kaydırma kullanıcı tarafından doğrulandı.
- Manuel parlaklık HWC özelliğiyle düzeldi. AOD ve uyanma sonrası
  parlaklık da doğrulandı.
- Arama ekranındaki kamera foreground-service hatası, uygulamanın
  istediği CAMERA runtime izni verilince gerçek çağrıda giderildi.
- Pil sağlığı ve döngü bilgisi Xiaomi düğümlerinden okundu.

## Aynı anda kullanılması gerekmeyen modüller

tools/oneui_* altındaki klasörler farklı aşamalardaki deneyleri içerir.
Bunlar tek bir toplu kurulum listesi değildir.

oneui_active_stream_trial, eski services.jar ve ses XML'i üzerine mount
uygulayan test modülüdür. Yeni imajda aynı düzeltmeler gömülüyse eski base
hash korumasına takılabilir. Guard'ı kaldırmayın.

oneui_backlight_trial, Xiaomi özelliğini Composer kurulmadan önce uygular.
Özellik aynı zamanda vendor build.prop içinde gömülüyorsa bu modül
gereksiz hale gelebilir. Bunu aday açılışında doğrulayın.

oneui_onyx_power tarihsel overlay denemesidir. Aynı RRO product imajında
yer alıyorsa tekrar bind eden bir kopya kullanmayın.

oneui_daily_support imaj adayını desteklemek için birleştirilmiş kaynaktır.
İçindeki işlemlerin önemli parçaları ayrı ayrı test edildi, birleşik
modülün yeni imajla açılışı henüz doğrulanmadı.

QESD modülü üretim bileşeni değildir ve kapalı tutulmalıdır.

## Değişikliğin nerede bulunduğunu ayırın

| Değişiklik | Konum | Yeni imajın tek başına taşıması beklenir mi |
| --- | --- | --- |
| services.jar, native kitaplıklar | İmaj veya geçici bind mount | Hangi yolun etkin olduğunu hash ile doğrula |
| Onyx power RRO | Product veya overlay denemesi | Yeni product içine konmuşsa evet |
| HWC backlight özelliği | Root modülü veya vendor build.prop | Native özellik adaya eklendiyse evet |
| SIM rehber hazır işareti | SettingsProvider global verisi | Hayır, ayrıca doğru slot için yayımlanmalı |
| Restricted networking ayarı | SettingsProvider global verisi | Hayır, mevcut kullanıcı durumundan etkilenir |
| Galaxy Store kullanıcıda kapatma | Paket yöneticisi kullanıcı durumu | Hayır |
| Kamera runtime izni | Paket yöneticisi izin durumu | İzin XML'i ve upgrade davranışı ayrı test edilmeli |
| Quick Share klasör sahipliği | Uygulamaya ait kullanıcı verisi | Hayır, eski UID cihazdan cihaza değişir |

Quick Share için bir geliştirme cihazında verilmiş iki klasörlük izin,
başka cihazların kullanıcı verisi üzerinde genel sahiplik onarımı yetkisi
olarak kullanılamaz. Sabit UID'yi başka telefona kopyalamayın.

## İmaj adayı ve tekrar üretim

Geliştirme oturumunda çalışan kurulumun salt okunur kopyalarından system,
vendor ve product adayları oluşturuldu ve fsck.erofs kontrolleri geçti.
Bilgisayara aktarım USB bağlantısı kesildiği için tamamlanmadı.
Paket açılış testinden geçmedi ve stabil sürüm değildir.

Bu canlı kopyalama yolu temiz donörlerden üretim için tam tarif oluşturmaz.
Yereldeki kullanıcı ayarları ve runtime izinleri dosya ağacının içinde
olmadığından ayrıca ele alınmalıdır.

Referans stage dosyasındaki services_patched.jar en son runtime JAR'ıyla
aynı dosya değildir. reference-inputs.json runtime-services kaydı son
clock yamasını içerir. Eski stage'e bakarak son düzeltmenin zaten gömülü
olduğunu varsaymayın.

## İlk katkı için önerilen sıra

1. preflight ve firmware kimliklerini doğrulayın.
2. REPRODUCIBILITY_GAPS_TR.md listesindeki üreticileri tamamlayın.
3. Her çıktı için girdi, yama sürümü, komut ve SHA-256 kaydı üretin.
4. Çakışan modülleri belirleyip tek bir adayın bağımlılıklarını sabitleyin.
5. Kamera/video, IMS ve uzun bekleme testlerini kapatın.
6. Açılış testinden geçmiş imaj setinin bütünlük bilgilerini yayımlayın.

Bir sonraki geliştirici mevcut testler geçti diye yeni donör üzerinde
aynı sonucun otomatik alınacağını varsaymamalıdır.
