# Cihaz doğrulama ve hata raporu

Test sonucuyla test eksikliğini ayrı tutun. Bu tablodaki önceki sonuçlar
geliştirme telefonuna aittir. Yeni imaj adayında yeniden uygulanmalıdır.

## Durum kategorileri

Bir sonucu raporlarken şu kategorilerden birini kullanın; kategori olmadan
yeni sonuç kabul etmeyin:

- Verified on physical device — cihazda doğrulandı
- Partially working — kısmen çalışıyor
- Working with workaround — geçici yöntemle çalışıyor
- Working but unsafe for release — çalışıyor ancak release profiline uygun değil
- Not working — çalışmıyor
- Not tested — test edilmedi
- Regression risk — gerileme olasılığı var
- Not validated on a clean build — temiz derlemede doğrulanmadı

Ayrıca mümkün olduğunda şunları kaydedin: test edilen artifact sürümü,
test tarihi, yöntem, beklenen ve gerçek sonuç, kanıt (log/ölçüm) ve bilinen
yan etkiler. Geliştirme profili (SELinux Permissive, FBE ve ADB kimlik
doğrulaması kapalı) ile release profili ayrıdır; geliştirme profilindeki
başarıyı release profiline taşımak için yeniden doğrulama gerekir.

| Alan | Önceki sonuç | Yeni adayda kabul ölçütü |
| --- | --- | --- |
| Açılış | Test modülleriyle normal açılışlar geçti | Arka arkaya normal açılış, kararlı system_server ve temel servisler |
| SELinux | Enforcing | Aynı durum korunmalı, yeni kurallar gerekçeli olmalı |
| Hoparlör | Cızırtı giderildi | Medya, zil, bildirim, alarm ve ses seviyesi |
| Görüşme | Üç yolda iki yönlü ses geçti | Ahize, hoparlör, Bluetooth ve geçişler |
| Arama ekranı | CAMERA izni sonrası geçti | Gerçek çağrıda ekran açık kalmalı, FGS hatası olmamalı |
| Bluetooth | Bağlantı ve ses testleri geçti | Kutu açılınca bağlantı, ekran kapalı tekrar bağlantı, ses ve kontroller |
| İnternet | Wi-Fi ve LTE doğrulandı | Uygulama üzerinden DNS/HTTPS, uyku sonrası erişim |
| SIM | İkinci slot ve rehber hazır işareti doğrulandı | Doğru slot, kişi sayısı, kapasite, açılış sonrası durum |
| IMS | Tamamlanmadı | Operatör kaydı, gerçek VoLTE ve varsa Wi-Fi araması |
| Kamera | Önizleme doğrulandı | Ön/arka fotoğraf, video, oynatma, flaş ve lens geçişleri |
| Mikrofon | Örnek veri alındı | Kayıt kalitesi ve farklı uygulama yolları |
| NFC | Hizmet ve önceki fiziksel tag testi geçti; NFC ayar ekranı NfcAdapter null hatasıyla kapandı, tekrarlanabilir | Aç/kapa, yeniden açılış, tag okuma ve ayar ekranının çökmeden açılması |
| DeX | Hareket/tıklama/kaydırma geçti | Oturum açma, sanal aygıt, çözünürlük ve uzun oturum |
| Manuel parlaklık | Fiziksel test geçti | Düşük/orta/yüksek, uyku sonrası ve AOD dönüşü |
| AOD | Saat ve uyanma geçti | Saat görünümü, uyanma ve parlaklık korunmalı |
| Otomatik parlaklık | Sorun açık, ertelendi | Kalibrasyon ve tercih modeli ayrı çalışma |
| Şarj | PD_PPS ve 90 W profil bildirimi görüldü | Düşük dolulukta gerçek akım/gerilim ve sıcaklık |
| Pil koruması | Doğrulanmadı | Ayarın gerçekten donanıma uygulanması |
| Uzun bekleme | Tamamlanmadı | Ekran kapalı saatlik tüketim, ağ ve Bluetooth devamlılığı |
| Kilit ve parmak izi | Ertelendi | Kimlik doğrulama/şifreleme tasarımından sonra ayrı test |
| Quick Share | Sahiplik onarıldı, yeni aktarım eksik | Gerçek dosya aktarımı ve yeniden açılış sonrası tekrar |
| MTP/OTG | Eksik | Host cihazla gerçek veri aktarımı ve aksesuar |
| QESD | Deneyde kaydoldu | Üretim entegrasyonu ve tüm ilgili işlevler |

## Hata bildirimi şablonu

```text
Cihaz modeli ve bölge
Donör build kimlikleri
Kaynak commit
Girdi/çıktı hash manifestleri
Etkin modüller
Tekrarlama adımları
Beklenen davranış
Gözlenen davranış
Test zamanı ve ilgili kısa log
Son çalışan aday
Geri dönüş sonucu
```

IMEI, IMSI, SIM kişi adları/numaraları, hesap bilgileri, Wi-Fi parolaları,
ADB anahtarları ve kişisel dosyaları rapora koymayın.

## Günlüklerin yorumu

Çökme tamponundaki satır sayısı çökme sayısı değildir.
Dosya başlangıç başlığı veya eski bir test girdisi de satır oluşturabilir.
Süreç adı, zaman, hata nedeni ve kullanıcı etkisiyle birlikte değerlendirin.

Bir yardımcı servisi durdurmak, onun işlevini Infinity X'e bağlamakla
aynı sonuç değildir. Durdurma bir mitigation olarak kaydedilmelidir.
Genel çökme tamponunda ilgisiz bir hata olması, çalışan ses/parlaklık
modüllerinin tekrar tekrar askıya alınmasını gerektirmez.
İlgili hizmetlerin PID kararlılığı ve işlev testleri temel alınmalıdır.

## Yayımlama kapısı

İmaj seti eksiksiz, özetleri doğrulanmış ve cihazda denenmiş olmalı.
Kurulumun hangi ek modüllere ihtiyaç duyduğu açıkça belirtilmeli.
Kaynak kontrollerinin yeşil olması ROM'un açıldığını veya günlük
kullanıma uygun olduğunu göstermez.
