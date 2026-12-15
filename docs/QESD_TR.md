# QESD geliştirme notu

## Hizmetin görevi

QESD, Qualcomm Enhanced SDK altyapısının bir parçasıdır. İncelenen sistem
uygulaması uygulama izinlerini, UID önem durumunu, konum sistem ayarını,
izin değişikliklerini ve paket kaldırılmasını izleyerek Qualcomm
vendor tarafına bilgi sağlar.

Bu projenin hedefi performans kazanımı iddiası değildir.
İlk somut hedef eksik sistem hizmetini doğru biçimde bağlamak ve sürekli
hizmet arama döngüsünü sonlandırmaktır. Pil, FPS veya konum doğruluğu
iyileşmesi ölçülmedi.

Resmi ürün bilgisi
[Qualcomm Enhanced SDK](https://www.qualcomm.com/smartphones/products/qesdk).

## Donör girdileri

- Infinity X system_ext/app/FrameworksUtilsSysService/FrameworksUtilsSysService.apk
- Infinity X system_ext/etc/vintf/manifest/vendor.qti.qesdsys.service.xml
- Gerektiğinde kullanılan libqesdk_ndk_platform.qti.so

Özgün uygulama android.uid.system paylaşır ve Infinity X platform imzasına
bağlıdır. Samsung platform imzası farklı olduğundan APK'yı aynı paylaşılan
UID ile doğrudan kurmak çalışmaz. Genel imza kontrolleri gevşetilmedi.

## Yapılan deneyler

1. QesdkSysServiceImpl(Context) özgün sınıfı ayrı system-UID app_process
   sürecinde oluşturuldu.
2. Özgün Binder arayüzü değiştirilmeden kaydedilmeye çalışıldı.
3. VINTF declaration error alındı.
4. Bildirim post-fs-data modülüyle dosya ağacına eklendi.
5. Yeni vintf fm okuması bildirimi gördü, ancak servicemanager eski
   önbelleği kullanmaya devam etti.
6. Tek bir servicemanager yeniden başlatma denemesi sonrasında
   IQesdSys/default arayüzü gerçekten kaydoldu.
7. Aynı deneme Android ses açılışını beklemede bıraktı.
   Bu yüzden servis yöneticisi yeniden başlatma yöntemi terk edildi.
8. Modül kapatıldı ve normal Android açılışına dönüldü.

Modülün açık olduğu normal açılışta init, QESD için yaklaşık yedi dakikada
1.332 yeniden deneme satırı kaydetti. Kullanıcıya görünen işlev kaybı veya
pil etkisi bu oturumda ölçülmedi. Bu nedenle sürekli arama döngüsünün
sonlandırılması üretim hedefi olarak kaldı.

## Üretim için gerekenler

- VINTF bildirimi servicemanager ilk okumasından önce imajda hazır olmalı.
- APK manifestindeki özel izin tanımları ve alıcılar incelenmeli.
- system UID ile çalışan deneme host'u için üretim güvenlik tasarımı yapılmalı.
- KernelSU alanını bütün bir üretim servisinin güvenlik alanı olarak kullanmayın.
- Özgün izin kontrolleri ve Binder kararlılığı korunmalı.
- Vendor istemcilerinin yalnız bağlandığı değil, gerçek çağrılarının da
  doğru sonuç verdiği doğrulanmalı.
- Ses, NFC, ağ ve açılışın aynı adayda geçtiği gösterilmeli.

tools/qesd_bridge_trial altındaki kod deney kaynağıdır.
Scripti kopyalayıp üretimde otomatik başlatmak tamamlanmış çözüm değildir.
VINTF kontrollerini kapatmak veya sahte başarı döndüren bir servis eklemek
bu işin kabul ölçütünü karşılamaz.
