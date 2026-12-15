# Tam yeniden üretimin önündeki açık işler

Bu dosya eksikleri saklamamak için vardır. Yeni bir geliştirici yalnızca
depoyu klonlayıp iki firmware indirerek test telefonunun son halini henüz
birebir üretemez. Aşağıdaki işler tamamlandıkça durumları değiştirin.

| İş | Gerekli teslim |
| --- | --- |
| Donör arşivleri | Kimlikler ve arşiv hash'leri firmware-lock.json içinde artık mevcut. Yeni indirilen dosyaların bu hash'lerle eşleşmesi doğrulanmalı. Samsung için etkileşimsiz doğrudan ZIP URL'si yok. |
| Son services zinciri | Stok girdiden son services.jar'a kadar patch sırası ve bayrakların manifesti |
| ixaudio çalıştırıcısı | launch yardımcı kodu ve derleme komutu |
| Ses istemci SO seti | Her SO'nun özgün kaynağı, yama yöntemi ve eşleşen hash seti |
| SecSettings | Smali/resource değişiklikleri, APK paketleme ve gerekli imza-blok işlemlerinin kaynağı |
| SystemUI | Fener seviye eşlemesinin tekrar üretilebilir patcher'ı |
| InputReader | onyx aygıt adı eşlemesinin kaynak patcher'ı |
| SurfaceFlinger | Eksiksiz native patcher ve girdi kontrolleri |
| SELinux | Kaynak politika ve son CIL birleştirme tarifi |
| Overlay'ler | IMS, NFC, power RRO için çapraz platform build komutları |
| DT2W | Kaynaklardan APK üreten otomatik görev |
| Vendor paketleme | Metadata koruyan, ses XML'i ve backlight özelliğini ekleyen genel betik |
| Destek modülü | Tek başına yeni adayla açılış ve geri dönüş doğrulaması |
| Güvenli varsayılanlar | Şifreleme, kilit, kimlik doğrulama ve ağ hata ayıklama kararlarının release profili |

## Bir üretici tamamlandığında

Her işin çıktısı için aşağıdakileri ekleyin.

- Stok girdinin model/build bilgisi ve SHA-256'sı.
- Gerekli araç sürümleri.
- Yalnızca proje yollarına yazan bir komut veya betik.
- Çıktı hash'i ve metadata doğrulaması.
- Desteklenmeyen girdide güvenli biçimde duran kontroller.
- Hangi cihazda ve hangi işlevlerle doğrulandığı.
- Orijinal dosyayı ve önceki çalışan durumu geri getirme yöntemi.

Bilinen hash'i başka dosyanın hash'iyle değiştirip başarı sağlanmış gibi
raporlamak eksik üreticiyi tamamlamaz.

## Hash manifestlerinin kapsamı

reference-stage-manifest.json bir tarihsel içerik envanteridir.
SOURCE_MANIFEST.json yayımlanan kaynak dosyaların içerik envanteridir.
Bir imaj setinin SHA256SUMS dosyası ise o adayın çıktı bütünlüğünü gösterir.
Bu üç dosya farklı sorulara cevap verir.

Yerel kaynak değiştiğinde SOURCE_MANIFEST.json yenilenmelidir.
Yeni donör veya patch çıktısı için ayrı input manifesti açın.
Eski referans manifestini yeni deneye uydurmak için sessizce değiştirmeyin.
