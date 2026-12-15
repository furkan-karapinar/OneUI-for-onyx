# Geliştirici başlangıç kılavuzu

Bu proje POCO F7 Global, kod adı onyx, üzerinde Infinity X 3.12 Android 16
altyapısıyla One UI 8 SM-S911B kullanıcı alanını çalıştırma çalışmasıdır.
Samsung servislerinin Xiaomi/Qualcomm karşılıklarına uyarlanmasını hedefler.

Depoyu klonlayarak kaynak incelemesine, destek araçlarını derlemeye ve belirli
patcher denemelerine başlanabilir. Bütün donör dosyalarını otomatik indirip
aynı ROM'u sıfırdan üreten eksiksiz bir pipeline henüz yoktur.
Bu ayrımın nedeni yalnızca firmware dosyalarının Git'te bulunmaması değildir.
Bazı hazırlanmış ikili dosyaların tüm üretim adımları da henüz kurtarılmamıştır.
[Dosya envanteri](INPUTS_TR.md) ve [eksik üreticiler](REPRODUCIBILITY_GAPS_TR.md)
hangi noktada durulması gerektiğini açıklar.

AI ile devam etmek için önce [AI_HANDOVER.md](AI_HANDOVER.md) belgesini ve
[firmware-lock.json](firmware-lock.json) dosyasını okuyun.

## 1. Çalışma bilgisayarı

Önerilen ortam Ubuntu 24.04 veya benzeri bir Linux dağıtımıdır. Windows üzerinde
WSL2 kullanılabilir. Dosya ağacı Linux dosya sisteminde tutulmalıdır.
Sahiplik, Unix izinleri, SELinux etiketleri ve security.capability değerleri
korunmalıdır. Bunları kaybeden bir Windows klasöründen imaj paketlemek desteklenen
bir üretim yolu değildir.

Bu iş akışı tam AOSP derlemesi değildir. Donör imaj çıkarma, smali ve ELF
patch işlemleri yapar. Birden fazla donör ve ara ağaç için en az 100 GB boş
alan planlamak ve 16 GB RAM kullanmak pratik bir başlangıç önerisidir.
Smali betikleri tek Java sürecine 6 GB heap ayırabilir. Alan ve bellek
gereksinimi seçilen firmware ile değişir.

## 2. Klonlama ve Linux araçları

```sh
git clone https://github.com/furkan-karapinar/OneUI-for-onyx.git
cd OneUI-for-onyx
git rev-parse HEAD

sudo apt-get update
sudo apt-get install git python3 python3-venv python3-pip openjdk-21-jdk erofs-utils attr lz4 unzip zip p7zip-full binutils llvm build-essential pkg-config

python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
mkdir -p local/downloads local/inputs local/stage local/work out
```

Depoda Python 3.10 veya üstü hedeflenir. requirements.txt geliştirme
ortamında gözlenen lz4 ve pyelftools sürümlerini sabitler.

WSL kullanıyorsanız klonu örneğin Linux home altında oluşturun.
ONEUI_WORK değişkenini /mnt/c veya /mnt/d altında tutmayın.
Betikler bu düzeni reddeder. Çıktı paketi daha sonra Windows diskine
kopyalanabilir.

## 3. Android SDK ve NDK

Android Studio veya resmi command-line tools paketini
[Android Developers](https://developer.android.com/studio) üzerinden edinin.
Test edilen paket ailesi API 36, Build Tools 36.0.0 ve NDK 28.2.13676358'dir.
Platform Tools için 37.0.0 geliştirme ortamında kullanılmıştır.
Güncel sürümü farklıysa sürüm çıktısını kendi raporunuza ekleyin.

SDK Manager bulunan kurulumda

```sh
export ANDROID_HOME="$HOME/Android/Sdk"
export PATH="$ANDROID_HOME/platform-tools:$ANDROID_HOME/build-tools/36.0.0:$PATH"
"$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" --licenses
"$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" --install "platform-tools" "platforms;android-36" "build-tools;36.0.0" "ndk;28.2.13676358"
```

Lisansları kendiniz okuyup kabul edin. Google'ın yeni Android CLI dağıtımında
sdkmanager bulunmuyorsa Android Studio'nun SDK Manager ekranından aynı paketleri
seçin veya resmi CLI belgesini izleyin. Üstteki komut mevcut sdkmanager
kurulumları içindir.

Resmi belgeler

- [SDK paket yöneticisi](https://developer.android.com/tools/sdkmanager)
- [NDK kurulumu](https://developer.android.com/studio/projects/install-ndk)
- [Platform Tools](https://developer.android.com/tools/releases/platform-tools)

## 4. Smali araçları

Framework patcher'ları Java ile çalıştırılabilir smali ve baksmali 2.5.2 JAR
dosyalarını bekler. Orijinal projenin
[README dosyası](https://github.com/JesusFreke/smali) indirme adresi olarak
Bitbucket'ı gösterir. GitHub Releases altında hayali bir v2.5.2 bağlantısı
kullanmayın.

```sh
python tools/download_smali.py
export SMALI_DIR="$HOME/tools/smali"
java -jar "$SMALI_DIR/smali-2.5.2.jar" --version
java -jar "$SMALI_DIR/baksmali-2.5.2.jar" --version
python tools/preflight.py tools
```

İndirme aracı yalnızca iki açık kaynak JAR'ını indirir, firmware indirmez.
Mevcut dosyaları değiştirmez. Kaydedilen SHA-256 değerleri yerel gözlemdir,
üreticinin imzaladığı bir doğrulama belgesi değildir.

Patcher'ların içindeki API=29 sabiti ile Android SDK API 36 farklı amaçlara
hizmet eder. Bu sabiti bütün dosyalarda topluca değiştirmeyin.
Eski 2.5.2 ile modern google/smali sürümünü de doğrulamadan birbirinin yerine
koymayın.

Native patcher için LLVM araçlarını seçebilirsiniz.

```sh
export NM=llvm-nm
export LLVM_OBJDUMP=llvm-objdump
llvm-nm --version
llvm-objdump --version
```

## 5. İlk inceleme

```sh
python tools/preflight.py tools
python -m compileall -q xmos tools
bash -n tools/unpack.sh
bash -n tools/repack.sh
```

Preflight salt okunurdur, telefona komut göndermez. Eksik araçlar için
sıfırdan farklı çıkış kodu verir.

İlk hedef bir cihazı değiştirmek olmamalı. Önce
[girdi dosyalarını](INPUTS_TR.md) hazırlayın, hashlerini kaydedin ve
[yeniden üretim adımlarını](BUILD_PIPELINE_TR.md) izleyin.

## 6. Hangi geliştirme yolu seçilmeli

| Amaç | Başlangıç |
| --- | --- |
| Framework davranışını anlamak | xmos/dextool.py ve ilgili patcher |
| Manuel parlaklığı incelemek | HANDOVER_TR.md, backlight modülü |
| Global pil profilini üretmek | tools/oneui_onyx_power/build.py |
| DeX sanal touchpad'i üretmek | tools/oneui_dex_touchpad/sec_touchpad.c |
| Ses sorununun devamını geliştirmek | framework ve services patcher'ları, ixaudio girdi grubu |
| QESD geliştirmek | QESD_TR.md |
| Tam imaj adayı üretmek | INPUTS_TR.md ve REPRODUCIBILITY_GAPS_TR.md tamamlanmalı |

Kilit/PIN, şifreleme ve boot zinciri ayrı doğrulama alanlarıdır.
Geliştirme telefonundaki kimlik doğrulama ve şifreleme ayarlarının kapalı
olması, dağıtılacak bir ROM için önerilen yapılandırma değildir.
