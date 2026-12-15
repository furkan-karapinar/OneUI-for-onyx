# Sık karşılaşılan durumlar

## WSL dağıtımı yok görünüyor

Bilgisayarda başka bir Windows kullanıcısının WSL kurulumu bulunması bu
oturumun o dağıtımı görebildiği anlamına gelmez. Kendi kullanıcı oturumunuzda
wsl --list --verbose çıktısını kontrol edin. Başka kullanıcının ext4.vhdx
dosyasını değiştirerek bu sorunu çözmeye çalışmayın.

## getfattr veya setfattr bulunamadı

Linux attr paketini kurun. İmaj ağacında xattr'ı kaybederek devam etmeyin.
Çıkartma tamamlandıktan sonra en az bir normal dosyanın SELinux etiketini
ve capability taşıyan dosyanın capability değerini karşılaştırın.

## fsck.erofs --xattrs EOPNOTSUPP veriyor

Seçenek derlemenin yardımında listelense de o binary'nin xattr çıkarma
yolu desteklenmiyor olabilir. Başarısız çıkarılmış ağacı geçerli kaynak
olarak kullanmayın. Metadata koruduğu doğrulanmış Linux araçlarıyla
yeniden çıkarın.

## Android mkfs.erofs std::bad_cast ile kapanıyor

One UI sistem C++ kitaplığıyla bu durum gözlendi.
Geliştirme denemesinde vendor C++ kitaplığıyla araç çalıştı.
Bu gözlem telefon üzerinde genel bir derleme tarifi veya vendor kitaplığını
sisteme değiştirme talimatı değildir. Tercih edilen yol Linux build
ortamıdır. Çalışan telefonda sistem kitaplığını bunun için değiştirmeyin.

## Smali dosyası bulunamıyor

SMALI_DIR dizininde smali-2.5.2.jar ve baksmali-2.5.2.jar bulunmalı.
java -jar ile sürüm çıktısını kontrol edin.
Google'ın farklı namespace kullanan smali 3.x ailesiyle aynı dosya
adını kullanmak sürüm uyumluluğu sağlamaz.

## Patcher assertion veya Unsupported input veriyor

Girdinin build, DEX sürümü, yöntem sayısı veya komut düzeni farklıdır.
Önce dosya hash'ini, hedef sınıfı ve yöntem disassembly'sini inceleyin.
Assert'i kaldırmayın. Yeni base için açıkça ayrı bir uyarlama yapın.

## Bir APK'yı yeniden imzaladım ama kurulmuyor

Paylaşılan UID, platform imzası, signature izinleri ve overlay politikaları
uygulamaya göre farklıdır. ZIP'i yeniden paketlemek veya eski imza bloğunu
tutmak geçerli kriptografik imza oluşturmaz.
Bir portta paket taraması geçmiş olması güvenli release imzasını
kanıtlamaz. Özel imza anahtarlarını depoya koymayın.

## Ses düzeldi ama sonraki açılışta geri gitti

Önce etkin JAR ve XML hash'lerini, kullanılan imaj setini ve modül
state/health kayıtlarını karşılaştırın.
repeat-suspended veya pending eski başarısız açılışı gösterebilir.
Hangi hatanın korumayı tetiklediğini anlamadan işaretleri silmeyin.

## SIM kart görünüyor ama SIM kişileri görünmüyor

Modem/SIM kaydı, RIL initPB özellikleri ve Samsung Contacts hazır işareti
ayrı katmanlardır. Yanlış slota hazır işareti yazmayın.
Yalnızca LOADED veya READY slotu ele alınmalı.
Kişi adını/numarasını loga basmak yerine sayıları ve kapasiteyi raporlayın.

## Sistem ağ erişimini doğruluyor ama uygulama internete çıkmıyor

Kabuk ping sonucu uygulama UID'sinin erişimini kanıtlamaz.
Restricted networking ve UID kısıtlamalarını, ardından gerçek uygulamanın
DNS/HTTPS erişimini ayrı değerlendirin.

## Parlaklık çubuğu hareket ediyor ama panel sabit

Android hedefi, Xiaomi brightness_clone hedefi ve fiziksel panel çıkışı
aynı ölçüm değildir. Bu cihazda doğrudan HWC backlight yolu gerekliydi.
Özellik Composer kurulmadan önce uygulanmalı. Sonradan property
değiştirmek constructor'da okunan bayrağı güncellemez.

## Otomatik parlaklık en altta kaldı

Kullanıcının son çubuk tercihi kısa vadeli modeli etkiler.
Sensör zaman ölçeği, hysteresis eşiği, kullanıcı tercihi ve panel
uygulama yolu ayrı doğrulanmalıdır. Manuel yolun düzelmesi otomatik
parlaklığın da tamamlandığı anlamına gelmez.

## QESD bildirimi dosyada var ama kayıt reddediliyor

Servicemanager bildirimi modül yüklenmeden önce önbelleğe almış olabilir.
QESD_TR.md deney sonucunu okuyun.
Servicemanager yeniden başlatmayı kalıcı kurulum yöntemi yapmayın.

## SHA256SUMS yok veya .incomplete kalmış

Derleme, doğrulama ya da aktarım bitmemiştir.
Dosyayı silip paketi tamamlanmış gibi sunmayın.
Eksik imajın var olan bir dosyayla aynı ada sahip olması yeterli değildir.
