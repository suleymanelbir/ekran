# ekran kullanım kılavuzu

[← README](../README.md)

**ekran**, Windows 10 ve 11 için hafif, açık kaynak bir ekran kaydedicidir. Tek kısayolla ekranını
kaydeder; kayıttan sonra videoyu kırpmanı, GIF yapmanı, gizli alanları bulanıklaştırmanı ve
istersen kendi sunucuna göndermeni sağlar. Hesap, filigran ya da süre sınırı yoktur.

Bu kılavuz, uygulamayı ilk kez kullanan biri için yazıldı. Bir konuyu arıyorsan aşağıdaki
içindekiler listesinden doğrudan ilgili bölüme atla.

## İçindekiler

1. [Kurulum](#1-kurulum)
2. [Hızlı başlangıç: ilk kayıt](#2-hızlı-başlangıç-ilk-kayıt)
3. [Tepsi simgesi ve menüsü](#3-tepsi-simgesi-ve-menüsü)
4. [Kayıt türleri](#4-kayıt-türleri)
5. [Ses](#5-ses)
6. [Kayıt sırasında](#6-kayıt-sırasında)
7. [Kayıttan sonra: kayıt kartı](#7-kayıttan-sonra-kayıt-kartı)
8. [Adım adım rehber](#8-adım-adım-rehber)
9. [Paylaşma ve sunucuya gönderme](#9-paylaşma-ve-sunucuya-gönderme)
10. [Komut satırı](#10-komut-satırı)
11. [Ayarlar başvurusu](#11-ayarlar-başvurusu)
12. [Kısayollar](#12-kısayollar)
13. [Dosyalar nerede?](#13-dosyalar-nerede)
14. [Gizlilik](#14-gizlilik)
15. [Sorun giderme ve sık sorulan sorular](#15-sorun-giderme-ve-sık-sorulan-sorular)
16. [Bilinen sınırlar](#16-bilinen-sınırlar)

---

## 1. Kurulum

ekran iki biçimde gelir. İkisi de aynı uygulamadır; yalnız kurulma biçimleri farklıdır.

| Paket | Ne zaman seçilir |
|---|---|
| `ekran-<sürüm>-setup.exe` | Normal kullanım. Başlat menüsüne eklenir, Windows'un uygulama listesinden kaldırılabilir. |
| `ekran-<sürüm>-portable.zip` | Kurulum yapmadan, bir klasörden (ör. USB bellekten) çalıştırmak için. |

İkisini de [Releases](https://github.com/suleymanelbir/ekran/releases/latest) sayfasından
indirebilirsin. Windows 10 ya da 11, 64 bit gerekir. FFmpeg paketin içinde gelir; ayrıca bir şey
kurman gerekmez.

### Kurulumlu sürüm (setup.exe)

1. `ekran-<sürüm>-setup.exe` dosyasını indir ve çalıştır.
2. Kurulum **yönetici izni istemez**. Uygulamayı `%LOCALAPPDATA%\Programs\ekran` klasörüne kurar.
3. Sihirbazda istersen iki seçeneği işaretle:
   - **Masaüstü simgesi** oluştur.
   - **Windows açılınca ekran'ı başlat**.
4. Bitti'ye bas. Kurulum Başlat menüsüne **ekran** kısayolunu ekler.

Kurulumdan sonra Başlat menüsünden **ekran**'ı aç; simgesi saat yanındaki tepside (bildirim
alanında) durur. Ayrı bir pencere açılmaz.

### Taşınabilir sürüm (portable zip)

1. `ekran-<sürüm>-portable.zip` dosyasını indir.
2. Zip'i istediğin bir klasöre çıkar. İçinden bir `ekran` klasörü çıkar.
3. Bu klasördeki `ekran.exe` dosyasını çalıştır.

Taşınabilir sürüm, ayarlarını ve günlüğünü kendi klasöründeki `veri\` alt klasörüne yazar
(klasördeki `portable.txt` dosyası bunu sağlar). Böylece bilgisayarda iz bırakmaz.

### "Windows bilgisayarınızı korudu" uyarısı (SmartScreen)

`setup.exe` ve `ekran.exe` henüz kod imzalama sertifikasıyla imzalı değil. Bu yüzden ilk
çalıştırmada Windows SmartScreen bir uyarı gösterebilir. Bu, dosyanın zararlı olduğu anlamına
gelmez; yayıncının doğrulanmadığını ve dosyanın henüz az indirildiğini gösterir.

1. Uyarıda **Ek bilgi** bağlantısına tıkla.
2. **Yine de çalıştır** düğmesine bas.

İstersen dosyayı Releases sayfasındaki SHA-256 özetiyle doğrulayabilirsin. PowerShell'de:

```powershell
Get-FileHash .\ekran-*-setup.exe -Algorithm SHA256
```

Çıkan değer Releases sayfasındakiyle aynıysa dosya bozulmamış ve değiştirilmemiştir.

### Güncelleme

ekran kendini güncellemez. Yeni sürüm çıkınca sana haber verir (bkz.
[Yeni sürüm bildirimi](#yeni-sürüm-bildirimi)); güncellemek için:

1. Yeni `setup.exe` dosyasını indir ve çalıştır.
2. Kurulum, çalışan ekran'ı kendisi kapatır ve yeni sürümü aynı yere kurar.
   Önceki kurulumda seçtiğin seçenekleri hatırlar.
3. Ayarların (`%APPDATA%\ekran`) korunur.

Taşınabilir sürümde: ekran'dan çık, yeni zip'i aç, eski klasördeki `veri\` klasörünü yeni klasöre
kopyala.

### Kaldırma

1. Windows'ta **Ayarlar → Uygulamalar** bölümünü aç.
2. Listede **ekran**'ı bul ve **Kaldır**'a bas.

Kaldırma, çalışan ekran'ı kapatır ve "Windows açılınca başlat" kaydını da siler. Ayarların
(`%APPDATA%\ekran`) ve kayıtların **silinmez**; istersen bu klasörleri elle silebilirsin.
Taşınabilir sürümü kaldırmak için klasörünü silmen yeterli.

---

## 2. Hızlı başlangıç: ilk kayıt

1. ekran'ı aç. Saat yanındaki tepside simgesi belirir ve kısa bir "ekran hazır" bildirimi çıkar.
2. `Ctrl+Shift+R` tuşlarına bas (ya da tepsi simgesine tıklayıp **Tam ekranı kaydet**'i seç). Tam ekran
   kaydı başlar.
3. Ekranın üstünde süreyi gösteren küçük bir **kayıt çubuğu** belirir. Bu çubuk videoya girmez.
4. İşin bitince yine `Ctrl+Shift+R`'ye bas ya da çubuktaki **Durdur** düğmesine tıkla.
5. Sağ altta **kayıt kartı** çıkar. Dosya adına tıklarsan video açılır; **Klasörü aç** ile
   kaydın durduğu klasörü görürsün.

Video varsayılan olarak `Videolar\ekran` klasörüne, `ekran_2026-12-14_10-30-05.mp4` gibi bir adla
kaydedilir.

> İpucu: Alan kaydı için `Ctrl+Shift+A`, pencere kaydı için `Ctrl+Shift+E`, ekran görüntüsü için
> `Ctrl+Shift+4` kullan. Bütün kısayollar [12. bölümde](#12-kısayollar).

---

## 3. Tepsi simgesi ve menüsü

ekran'ın penceresi yoktur; her şey tepsideki simgeden yönetilir. Kayıt sürerken simge değişir.

- **Sol ya da sağ tık:** menüyü açar.
- Ayarlar'da **Tepsi simgesine tek tıkla kaydı başlat/durdur** açılırsa sol tık menüyü açmak yerine tam
  ekran kaydını başlatır ya da durdurur.

Menüdeki öğeler (yanlarında o anki kısayolları yazar):

| Menü öğesi | Ne yapar |
|---|---|
| **Tam ekranı kaydet** / **Kaydı durdur** | Tam ekran kaydını başlatır; kayıt sürerken durdurur. |
| **Kaydı duraklat** / **Kaydı sürdür** | Yalnız kayıt sürerken görünür. |
| **Alan kaydet** | Kaydedilecek alanı fareyle seçtirir. |
| **Pencere kaydet** | Kaydedilecek pencereyi seçtirir. |
| **Ekran görüntüsü al** | Alan seçtirir, PNG olarak kaydeder ve panoya kopyalar. |
| **Ses: …** | Alt menü: Sistem sesi / Mikrofon / Sistem sesi + mikrofon / Ses yok. |
| **Kayıt klasörünü aç** | Kayıtların durduğu klasörü açar. |
| **Ayarlar…** | Ayarlar penceresini açar. |
| **Yeni sürüm: … · indir** | Yalnız yeni sürüm varsa görünür; indirme sayfasını açar. |
| **Hakkında** | Sürüm, lisans, kaynak kod bağlantısı ve diğer projelerimiz. |
| **Çık** | Uygulamayı kapatır. Kayıt sürüyorsa önce kaydı kaydeder. |

Alan, pencere ve ekran görüntüsü öğeleri yalnız kayıt yokken kullanılabilir.

### Hakkında penceresi

Tepside **Hakkında**: sürüm, lisans, lisans metinleri, kaynak kod bağlantısı ve diğer projelerimiz.
**Güncellemeleri denetle** düğmesi son sürümü hemen sorar.

### Tek kopya

Uygulama tek kopya çalışır: ikinci kez açılınca yeni simge açılmaz, çalışan kopya açık penceresini
öne getirir ya da hazır olduğunu bildirir.

### Dil

Arayüz Türkçe ya da İngilizce olabilir. Varsayılan Windows'un dilidir.

1. Tepside **Ayarlar…** → **Genel** sekmesi.
2. En üstteki **Dil / Language** listesinden *Windows'un dili*, *Türkçe* ya da *English* seç.
3. **Kaydet**'e bas ve ekran'ı yeniden başlat. Değişiklik uygulama yeniden başlatılınca geçerli olur.

Komut satırı da aynı dili kullanır. `EKRAN_LANG=en` ortam değişkeni ikisini de zorlar.

### Yeni sürüm bildirimi

Uygulama günde en fazla bir kez GitHub'a son sürümün numarasını sorar (`api.github.com`, yalnız
`ekran/<sürüm>` tarayıcı kimliğiyle; başka bilgi gönderilmez). İlk denetim açılıştan yaklaşık
30 saniye sonra yapılır.

- Yeni sürüm varsa bir kez bildirim çıkar ve tepsi menüsünde **Yeni sürüm: … · indir** satırı görünür.
- Bu satıra tıklamak indirme sayfasını açar. Uygulama kendini güncellemez.
- Kapatmak için: **Ayarlar → Genel → Başlangıç → Yeni sürüm çıkınca haber ver** kutusunun işaretini kaldır.

---

## 4. Kayıt türleri

Video her zaman MP4 olarak kaydedilir. "Tam ekran" birincil monitörün tamamıdır.

### Tam ekran

- `Ctrl+Shift+R` ya da tepside **Tam ekranı kaydet**: kaydı başlatır.
- Aynı yollardan biri kaydı durdurur.

### Alan

1. `Ctrl+Shift+A`'ya bas ya da tepside **Alan kaydet**'i seç.
2. Ekran kararır. Kaydedilecek alanı fareyle sürükleyerek seç. Seçerken alanın boyutu görünür.
   - Sürüklemeden **tıklamak**, o ekranın tamamını seçer.
   - **Esc** ya da **sağ tık** iptal eder.
3. Fareyi bırakınca kayıt başlar. Kaydedilen alanın **dışında** kırmızı bir çerçeve durur;
   çerçeve videoya girmez.
4. Kayıttayken aynı kısayol (`Ctrl+Shift+A`) kaydı durdurur.

### Pencere

1. `Ctrl+Shift+E`'ye bas ya da tepside **Pencere kaydet**'i seç.
2. Fareyi gezdir: imlecin altındaki pencere aydınlanır, başlığı ve boyutu görünür.
3. Kaydetmek istediğin pencereye tıkla. Pencere öne gelir ve alanı kaydedilir.
   - **Boş yere** tıklamak o ekranın tamamını seçer.
   - **Esc** ya da **sağ tık** iptal eder.
4. Kayıttayken aynı kısayol (`Ctrl+Shift+E`) kaydı durdurur.

> Dikkat: Pencere kayıt sırasında taşınırsa kaydedilen alan yerinde kalır; pencereyi izlemez.

### Ekran görüntüsü

1. `Ctrl+Shift+4`'e bas ya da tepside **Ekran görüntüsü al**'ı seç.
2. Alanı fareyle seç. Tıklamak o ekranın tamamını alır; Esc ya da sağ tık iptal eder.
3. Görüntü kayıt klasörüne PNG olarak yazılır ve **panoya kopyalanır**; bir yere yapıştırabilirsin.
4. "Ekran görüntüsü panoda" bildirimine tıklamak dosyayı klasörde gösterir.

Fare imleci ekran görüntüsüne girmez. Dosya adı, videolar gibi
[dosya adı kalıbına](#dosya-adı) göre verilir.

### Geri sayım

Varsayılan olarak kayıt hemen başlar. İstersen kayıttan önce 3-2-1 saydırabilirsin.

1. **Ayarlar → Genel → Kalite** bölümünde **Geri sayım** listesinden *3 saniye*, *5 saniye* ya da
   *10 saniye* seç (varsayılan: *Yok, hemen başla*).
2. Kayıt başlatınca kaydedilecek alanın ortasında 3-2-1 çıkar. Sayaç videoya girmez.
3. Sayaca tıklamak ya da kısayola yeniden basmak iptal eder.

### Dosya adı

- Varsayılan ad: `ekran_2026-12-14_10-30-05.mp4`.
- **Ayarlar → Genel → Kayıt yeri ve adı → Dosya adı** kutusuna bir kalıp yazarak değiştirebilirsin.
  Kutunun altında örnek ad görünür.
- Kullanılabilen alanlar:

  | Alan | Örnek |
  |---|---|
  | `{tarih}` | 2026-12-14 |
  | `{saat}` | 10-30-05 |
  | `{yil}` | 2026 |
  | `{ay}` | 12 |
  | `{gun}` | 14 |

  Örnek kalıp: `toplanti_{tarih}`.
- Aynı ad varsa sonuna `_2`, `_3` eklenir; var olan dosyanın üstüne yazılmaz.
- **Kayıt bitince ad sor** açıksa kayıt kartı ad kutusu hazır açılır (Enter kaydeder, Esc geçer).
- Komut satırında: `ekran record -o "C:\Videolar\demo.mp4"`.

---

## 5. Ses

Dört ses seçeneği vardır. Varsayılan **Sistem sesi**dir (bilgisayardan çıkan ses kaydedilir,
mikrofon kapalıdır).

| Seçenek | Ne kaydedilir |
|---|---|
| Sistem sesi | Hoparlörden / kulaklıktan çıkan ses |
| Mikrofon | Yalnız mikrofon |
| Sistem sesi + mikrofon | İkisi birlikte |
| Ses yok | Sessiz video |

Seçmek için iki yol var:

- Tepsi simgesine sağ tıkla → **Ses** alt menüsü.
- **Ayarlar → Genel → Ses**.

Seçim `%APPDATA%\ekran\ayarlar.json` dosyasında saklanır ve sonraki kayıtta geçerli olur.
Bilgisayarda mikrofon bulunamazsa mikrofonlu seçeneklerin yanında *(mikrofon bulunamadı)* yazar.

### Kayıt sırasında mikrofon

- Mikrofon açıkken kayıt çubuğunda kırmızı **Mikrofon** etiketi ve canlı ses seviyesi görünür.
- Etikete tıklamak mikrofonu kayıt sürerken **sessize alır** (etikette *Sessiz* yazar);
  yeniden tıklamak açar.
- Mikrofonu sessize aldıysan duraklatıp sürdürünce de sessiz kalır.

### Kulaklık takınca

Kayıt sırasında kulaklık takılırsa (ya da çıkarılırsa) sistem sesi kendiliğinden yeni aygıta geçer;
kayıt kesilmez.

---

## 6. Kayıt sırasında

### Kayıt çubuğu

Kayıt sürerken ekranın üstünde (alan ve pencere kaydında alanın hemen üstünde) bir çubuk durur.
Çubuk **sürüklenebilir** ve **videoya girmez**. Üzerinde şunlar vardır:

- Süre sayacı.
- Mikrofon etiketi ve seviye göstergesi (mikrofon açıksa).
- **Duraklat** düğmesi.
- **Kalem** düğmesi (ekrana çizim).
- **Durdur** düğmesi.

Durdurunca çubukta kısa bir süre *Kaydediliyor… / Dosya yazılıyor* görünür, sonra kayıt kartı açılır.

### Duraklat / sürdür

Kaydı durdurmadan ara vermek için üç yol var:

- Çubuktaki **Duraklat** düğmesi,
- tepside **Kaydı duraklat**,
- `Ctrl+Shift+F9`.

Duraklatınca sayaç durur ve çubukta *Duraklatıldı* yazar. **Sürdür** ile (ya da aynı kısayolla)
devam edilir. Durdurunca parçalar **kalite kaybı olmadan** tek dosyada birleşir.
Mikrofonu sessize aldıysan sürdürünce de sessiz kalır.

### Tuş ve tıklama gösterimi

Eğitim ve sunum videolarında izleyicinin neye bastığını görmesi için. Varsayılan kapalıdır.

1. **Ayarlar → Genel → Kayıtta göster** bölümünü aç.
2. **Tuşlar** listesinden bir kip seç:
   - *Gösterme* (varsayılan),
   - *Yalnız kısayollar (Ctrl+C, Enter, Esc…)*,
   - *Tüm tuşlar*.
3. İstersen **Fare tıklamalarını göster** kutusunu işaretle.

Nasıl görünür:

- Basılan kısayol kayıt alanının alt ortasında belirir. Aynı tuş tekrarlanınca "×2" yazar.
- Tıklanan yerde bir halka çıkar: sol tık **mavi**, sağ tık **turuncu**.
- İkisi de **videoya girer**.

Gizlilik için önemli:

- **Yalnız kısayollar** kipi Ctrl/Alt/Win birleşimlerini ve Enter, Esc, F tuşları, oklar gibi özel
  tuşları gösterir. Düz yazılan harfler ve AltGr karakterleri (ör. `@`) **gösterilmez**; böylece
  parolalar videoya girmez.
- **Tüm tuşlar** her şeyi gösterir. Dikkat: yazdığın her şey (parolalar dahil) videoda görünür.

### Fare imleci

**Ayarlar → Genel → Kayıtta göster → Fare imlecini göster** (varsayılan açık). Kapatırsan imleç
videoda görünmez.

### Kamera

Kaydedilen alanın köşesinde yuvarlak bir kamera (web kamerası) görüntüsü gösterir. Varsayılan kapalıdır.

1. **Ayarlar → Genel → Kayıtta göster → Kamera** listesinden seç:
   - *Kapalı* (varsayılan),
   - *İlk bulunan kamera*,
   - ya da adıyla belirli bir kamera.
2. Yanındaki listeden boyutu seç: *Küçük*, *Orta* (varsayılan) ya da *Büyük*.

Kayıt sırasında:

- Kamera görüntüsü kaydedilen alanın **sağ alt** köşesinde durur ve **videoya girer**.
- **Sürükleyerek** taşınır.
- **Fare tekerleğiyle** büyür / küçülür.
- **Çift tıklayınca** köşe değiştirir.

Kamera geri sayım başlarken açılır, böylece ısınması kayda girmez. Kayıt bitince kapanır.
Kamera bulunamazsa bir uyarı çıkar ve kayıt kamerasız sürer.

### Ekrana çizim

Kayıt sırasında kaydedilen alanın üstüne kalem, ok ve kutu çizebilirsin. Çizimler **videoya girer**;
araç çubuğu girmez.

**Çizimi açmak için:** kayıt çubuğundaki **kalem** düğmesi ya da `Ctrl+Shift+F8`.
Çizim yalnız kayıt sürerken ya da duraklatılmışken açılır.

Çizim kipinde kaydedilen alanın altında bir araç çubuğu çıkar:

- Araçlar: **Kalem**, **Ok**, **Kutu**.
- 5 renk: kırmızı, sarı, yeşil, mavi, beyaz.
- **Geri al**: son çizimi siler.
- **Temizle**: bütün çizimleri siler.
- **Bitti · Esc**: çizimden çıkar.

Çizim kipinde fare tuvale gider; alttaki uygulamalara tıklanmaz.

**Çizimden çıkmanın dört yolu:**

1. **`Esc`**: hangi pencere önde olursa olsun çalışır.
2. **Sağ tık**: tuvalin herhangi bir yerinde.
3. Araç çubuğunda **Bitti**.
4. `Ctrl+Shift+F8` (ya da kayıt çubuğundaki kalem düğmesi).

Çıkınca çizimler ekranda kalır, tıklamalar yeniden uygulamalara geçer. Yeniden çizim kipine girip
devam edebilirsin. **Kayıt bitince çizimler silinir.**

Çizim kipindeyken kullanılabilen tuşlar:

| Tuş | İş |
|---|---|
| `P` | Kalem |
| `A` | Ok |
| `B` | Kutu |
| `Ctrl+Z` | Geri al (son çizimi sil) |
| `Delete` (ya da `Backspace`) | Temizle (bütün çizimleri sil) |
| `Esc` | Çizimden çık |

---

## 7. Kayıttan sonra: kayıt kartı

Kayıt bitince ekranın sağ altında bir **kayıt kartı** çıkar. Kart birkaç saniye sonra kendiliğinden
kapanır; fare üstündeyken ya da bir iş sürerken (gönderme, GIF, hata mesajı) kapanmaz. **✕** ile
hemen kapatabilirsin.

Kartta:

| Öğe | Ne yapar |
|---|---|
| Dosya adı | Tıklamak videoyu açar. |
| **Klasörü aç** | Videoyu klasörde gösterir. |
| **Kopyala** | Videoyu panoya **dosya olarak** koyar; bir sohbete ya da klasöre yapıştırabilirsin. |
| **Gönder** | Yalnız paylaşım ayarlıysa ve otomatik gönderim kapalıysa görünür (bkz. [9. bölüm](#9-paylaşma-ve-sunucuya-gönderme)). |
| **Yeniden adlandır** | Dosyanın adını değiştirir (`F2`). |
| **Kırp** | Videonun başını ve sonunu keser. |
| **GIF yap** | Videodan GIF üretir. |
| **Bulanıklaştır** | Videoda gizlenecek alanları seçtirir. |
| **Rehber** | Yalnız adım kaydı açıkken kaydedilen videolarda görünür (bkz. [8. bölüm](#8-adım-adım-rehber)). |

Kırpma ve bulanıklaştırma yeni bir video üretir; bitince o yeni video için yeni bir kart açılır
(*Kırpılmış video kaydedildi* / *Gizlenmiş video kaydedildi*). GIF ve gönderme o karttan da
yapılabilir; rehber ise yalnız orijinal videonun kartından çıkar.

### Yeniden adlandır

1. Kartta **Yeniden adlandır**'a bas (ya da kart seçiliyken `F2`).
2. Dosya adı bir kutuya dönüşür. Yeni adı yaz ve **Enter**'a bas. **Esc** vazgeçer.

Kurallar:

- Uzantı (`.mp4`) korunur; yazmana gerek yok.
- Windows'un kabul etmediği karakterler `_` olur.
- Aynı adda dosya varsa üzerine yazılmaz; uyarı çıkar.
- Gönderme ya da GIF sürerken ad değiştirilemez; iş bitince dene.
- GIF, bulanıklaştırma ve gönderme yeni adla çalışır. Adım dosyası (rehber için) da yeni adla taşınır.

### Kırp

Videonun başındaki ve sonundaki gereksiz kısımları keser.

1. Kartta **Kırp**'a bas. *Baştan ve sondan kes* penceresi açılır.
2. Zaman çubuğundaki iki tutamaçla **başlangıç** ve **bitişi** seç. Önizlemede sürüklediğin
   tutamacın karesi görünür.
   - `←` / `→`: seçili tutamacı onda bir saniye kaydırır.
   - `Shift` ile: bir saniye kaydırır.
3. İstersen **Kaydettikten sonra orijinali Geri Dönüşüm Kutusu'na taşı** kutusunu işaretle.
4. **Kırp ve kaydet**'e bas.

Seçilen aralık **kare doğruluğunda** kesilip `<ad>_kirpik.mp4` olarak yazılır; ses korunur.
Kalan parça en az 0,5 saniye olmalı. Videonun tamamı seçiliyken kırpılamaz.

Komut satırı: `ekran trim DOSYA --start 2 --end 1:30` ya da `--cut-end 3` (sondan 3 sn).

### GIF yap

1. Kartta **GIF yap**'a bas. Kartta ilerleme görünür.
2. Bitince videonun yanına aynı adla `.gif` yazılır. Kartta boyutu ve *kopyala* /
   *klasörde göster* bağlantıları çıkar; düğme **GIF'i kopyala** olur.

Ayrıntılar:

- Varsayılan 10 kare/sn, en fazla 960 px genişlik. **Ayarlar → Genel → Kalite → GIF** satırından
  değişir (5/10/15/20 kare/sn; en fazla 480/640/960/1280 px). Küçük video büyütülmez.
- Renkler videonun kendi renklerinden çıkarılan paletle seçilir; yazılar okunaklı kalır.
- Uzun videoda (GIF 300 kareden fazla olacaksa) önce uyarır: *yine de yap* ya da *önce kırp*.

### Bulanıklaştır

Parola, API anahtarı, e-posta adresi gibi görünmemesi gereken yerleri gizler.

1. Kartta **Bulanıklaştır**'a bas. *Gizlenecek alanları seç* penceresi açılır ve videonun bir karesi
   görünür.
2. Kare üzerinde gizlenecek alanı **sürükleyerek** bir kutu çiz. İstediğin kadar kutu çizebilirsin.
   - Kutuyu sürükleyerek **taşı**.
   - Seçili kutunun **köşe ve kenar tutamaçlarıyla** boyutunu değiştir.
   - **Sağ tık** ya da **Delete**: kutuyu sil. **Tümünü temizle**: hepsini sil.
3. **Etki** seç:
   - **Bulanık**,
   - **Pikselli**,
   - **Siyah kutu**.
4. (İsteğe bağlı) Kutuyu yalnız belli saniyelere sınırla (aşağıya bak).
5. (İsteğe bağlı) **Kaydettikten sonra orijinali Geri Dönüşüm Kutusu'na taşı** kutusunu işaretle.
6. **Gizle ve kaydet**'e bas. Sonuç `<ad>_gizli.mp4` olarak yazılır; ses korunur.

**Zaman aralığı:** kutu varsayılan olarak videonun **tamamında** gizler. Yalnız belli bir aralıkta
gizlemek için:

1. Kutuyu seç.
2. Kaydırıcıyı gizlemenin başlayacağı saniyeye getir ve **Buradan başlasın**'a bas.
3. Kaydırıcıyı bitmesi gereken saniyeye getir ve **Burada bitsin**'e bas.
4. Geri almak için **Tüm video**.

O karede etkin olmayan kutu soluk görünür. Seçili kutunun aralığı pencerede yazılıdır.

> Önemli: Bulanık etki çok küçük yazılarda tahmin edilebilir kalabilir. Kesin gizlilik için
> **Siyah kutu** önerilir. Orijinal video ayrı bir dosya olarak kalır; paylaşmadan önce silmeyi ya
> da Geri Dönüşüm Kutusu'na taşımayı unutma.

### Rehber

Kartta **Rehber** düğmesi, yalnız *Rehber için adımları kaydet* açıkken kaydedilen videolarda
görünür. Ayrıntılar bir sonraki bölümde.

---

## 8. Adım adım rehber

ekran, kayıt sırasındaki tıklamalardan ve kısayollardan **adım adım, ekran görüntülü bir rehber**
çıkarabilir. "Bir programda şu ayar nasıl yapılır" gibi anlatımlar için idealdir: her adımda
tıklanan yer işaretli bir görüntü ve "“Kaydet” düğmesine tıkla" gibi bir açıklama olur.

### 1. Adım kaydını aç

1. Tepside **Ayarlar…** → **Genel** sekmesi → **Kayıtta göster** bölümü.
2. **Rehber için adımları kaydet** kutusunu işaretle (varsayılan kapalı).
3. **Kaydet**'e bas.

Bu ayar tuş/tıklama **gösteriminden** bağımsızdır: gösterim kapalıyken de adımlar kaydedilir,
ama ekranda bir şey görünmez.

### 2. Kaydet

Normal bir kayıt yap (tam ekran, alan ya da pencere). Kayıt sırasında şunlar videonun yanındaki
`<ad>.steps.json` dosyasına yazılır:

- **Tıklamalar**: sol, sağ, orta tık ve çift tıklama; nereye tıklandığı ve hangi anda.
- **Kısayollar**: Ctrl/Alt/Win ile basılan tuşlar, ayrıca Enter, Esc, Tab, Del ve F tuşları.
- Tıklanan **öğenin görünen adı ve türü** (düğme, menü öğesi, sekme, onay kutusu…), Windows'un
  erişilebilirlik arayüzünden okunabildiği kadarıyla.
- O an öndeki **pencerenin başlığı**.

Şunlar **atlanır**:

- Duraklatılan aralıktaki tıklamalar ve tuşlar.
- Kaydedilen alanın dışındaki tıklamalar (videoda görünmeyecekleri için).
- Düz yazılan metin (bkz. [Gizlilik](#rehberin-gizliliği)).

Kayıtta hiç tıklama ya da kısayol yoksa adım dosyası yazılmaz ve kartta **Rehber** düğmesi çıkmaz.

### 3. Rehberi hazırla

1. Kayıt kartında **Rehber**'e bas.
2. ekran her adım için videodan bir kare alır ve tıklanan yere kırmızı bir işaret koyar. Kartta
   *Rehber hazırlanıyor… %* görünür.
3. Bitince **Rehberi düzenle** penceresi açılır.

Art arda yapılan çift tıklamalar tek "Çift tıkla" adımı olur; art arda basılan aynı tuş da tek
adımda birleşir (ör. "Tab tuşuna bas ×3").

### 4. Rehberi düzenle

Düzenleme penceresinde rehber sayfası henüz yazılmamıştır; adımları istediğin gibi
değiştirebilirsin.

| Yer | Ne yapılır |
|---|---|
| **Rehber başlığı** (üstte) | Rehberin başlığı. Boş bırakırsan video adı kullanılır. |
| **Adımlar · sürükleyerek sırala** (solda) | Adımların küçük resimleri, numarası, başlığı ve videodaki anı. Sürükleyerek sırasını değiştir. |
| **Yukarı** / **Aşağı** | Seçili adımı bir yukarı / aşağı taşır. |
| **Adımı sil** (ya da `Delete`) | Seçili adımı rehberden çıkarır. |
| Önizleme (sağda) | Seçili adımın işaretli görüntüsü, anı ve pencere başlığı. |
| **Adım başlığı** | Adımın başlığını değiştir. Boş bırakırsan ekran'ın önerdiği başlık kalır. |
| **Açıklama** | Adımın altına yazılacak açıklama (isteğe bağlı). Boş satırla paragraf ayırabilirsin. |

Bitince **Rehberi oluştur**'a bas. **Vazgeç** rehberi yazmadan kapatır (kartta *Rehber
oluşturulmadı.* yazar). En az bir adım kalmalıdır.

### Adım başlıkları

ekran her adım için kendiliğinden bir başlık önerir:

| Olay | Örnek başlık |
|---|---|
| Adı okunabilen bir düğmeye tıklama | “Kaydet” düğmesine tıkla |
| Menü öğesi, sekme, bağlantı, onay kutusu… | “Dosya” menüsüne tıkla, “Genel” sekmesine tıkla |
| Adı okunamayan yere tıklama | Tıkla / Çift tıkla / Sağ tıkla |
| Kısayol | Ctrl + S tuşlarına bas |
| Tek tuş | Enter tuşuna bas |

Bazı programlar öğe adlarını Windows'a bildirmez; o zaman başlık yalnız "Tıkla" olur. Düzenleme
penceresinde **Adım başlığı** kutusundan kendin yazabilirsin.

### Çıktı dosyaları

Rehber videonun yanındaki `<ad>_rehber\` klasörüne yazılır (İngilizce arayüzde `<ad>_guide\`):

| Dosya | İçerik |
|---|---|
| `index.html` | Tarayıcıda açılan rehber sayfası. Üstte video; her adımın **▶** düğmesi videonun o anına atlar. Yazdırılabilir (yazdırırken video ve düğmeler gizlenir). Koyu / açık temaya uyar. |
| `rehber.md` | Aynı rehber, Markdown biçiminde (wiki, GitHub, Notion gibi yerlere yapıştırmak için). |
| `adim-01.jpg`, `adim-02.jpg`… | Her adımın işaretli ekran görüntüsü. |

Rehber bitince sayfa kendiliğinden açılır. Kartta **Rehberi aç** düğmesi ve *aç* / *klasörde göster*
bağlantıları çıkar.

`index.html` videoyu bir üst klasörden (`../<ad>.mp4`) okur. Rehberi başka yere taşırken videoyu da
aynı düzenle taşı; video bulunamazsa sayfa videosuz, yalnız adımlarla görünür.

Komut satırından da üretilebilir (düzenleme penceresi açılmaz):

```powershell
ekran-cli guide DOSYA [-o klasör]
```

Videonun yanında `<ad>.steps.json` olmalı.

### Rehberin gizliliği

- Kayıt sırasında **yalnız** tıklamalar ve kısayollar (Ctrl/Alt/Win ile, Enter, Esc, Tab, Del,
  F tuşları) kaydedilir. **Düz yazılan metin (parolalar dahil) hiçbir zaman kaydedilmez.**
- Tıklanan öğeden yalnız **görünen adı** (ör. düğmenin üstündeki "Kaydet") okunur. Metin
  kutularının **içeriği hiçbir zaman okunmaz**. Çok uzun adlar (ör. bir belgenin tamamı) atılır.
- Öndeki pencerenin başlığı adım dosyasına ve rehbere yazılır. Pencere başlığında gizli bir bilgi
  (ör. bir belge adı) varsa düzenleme penceresinde kontrol et; gerekirse `.steps.json` dosyasını sil.
- Her şey bilgisayarında kalır; rehber hiçbir yere gönderilmez.

### Konuşmayı yazıya dökme

Kayıt sırasında anlattıklarını rehbere otomatik yazdırabilirsin: her adımın altına o adımda
söylediklerin açıklama olarak girer, rehber klasörüne de altyazı dosyası (`altyazi.srt`) konur.

1. Tepside **Ayarlar…** → **Genel** → **Kayıtta göster**.
2. **Rehber için adımları kaydet** açıkken altındaki **Konuşmayı yazıya dök (adım açıklamalarına)**
   kutusunu işaretle.
3. Modeli seç:
   - **Hızlı (temel) · 148 MB**: çoğu anlatım için yeterli, hızlı.
   - **Daha doğru (küçük) · 488 MB**: Türkçede daha az hata yapar, yazıya dökme daha uzun sürer.
4. Dili seç: **Dil: otomatik**, **Türkçe** ya da **English**. Hep aynı dilde anlatıyorsan dili
   seçmek sonucu iyileştirir.
5. İlk kullanımda **İndir (… MB)** düğmesine bas. Model bir kez indirilir (Hugging Face'ten) ve
   ayar klasöründeki `modeller\` altına konur. Bitince *Model hazır.* yazar.
6. **Kaydet**'e bas.

Bundan sonra **Rehber**'e bastığında önce ekran görüntüleri çıkarılır, sonra konuşma yazıya
dökülür (ilerleme kartta görünür). Bu işlemciye bağlıdır: yavaş ya da meşgul bir bilgisayarda
videonun süresinin birkaç katı sürebilir (ör. 16 saniyelik konuşma, %100 yükteki eski bir
işlemcide hızlı modelle ~1 dakika); küçük model yaklaşık üç kat daha yavaştır. Düzenleme
penceresinde her adımın **Açıklama** alanı dolu gelir; yanlış duyulan kelimeleri orada düzelt.

- **Ses bilgisayardan çıkmaz.** Yazıya dökme bu bilgisayarda, paketteki FFmpeg'in whisper.cpp
  desteğiyle yapılır; internet yalnız modeli bir kez indirmek için gerekir.
- Kayıtta ses yoksa (Ses: *Ses yok*) yazıya dökme atlanır, rehber yine çıkar.
- Model indirilmemişse rehber yazıya dökümsüz çıkar. Yazıya dökme bir hata verirse rehber yine
  çıkar; düzenleme penceresinin altında kırmızı bir uyarı görünür.
- Komut satırından: önce `ekran-cli speech-model` (ya da `ekran-cli speech-model small`), sonra
  `ekran-cli guide DOSYA --speech [--model small] [--language tr]`.

---

## 9. Paylaşma ve sunucuya gönderme

### Paylaşım (webhook / n8n, MinIO / S3, SFTP)

Kayıt bitince videoyu kendi sunucuna ya da bir otomasyon akışına gönderebilirsin.
**Varsayılan kapalı**; açmadıkça hiçbir şey gönderilmez.

**Kurmak için:**

1. Tepside **Ayarlar… → Paylaşım** sekmesi.
2. **Paylaşımı aç** kutusunu işaretle.
3. **Hedef** seç: *Webhook (n8n)*, *MinIO / S3* ya da *SFTP (scp)*.
4. Hedefin alanlarını doldur (aşağıya bak).
5. İstersen **Kayıt bitince sormadan gönder** kutusunu işaretle.
6. **Bağlantıyı dene** ile ayarları sına. Bu deneme hiçbir dosya yazmaz.
7. **Kaydet**.

**Gönderim:**

- Otomatik gönderim kapalıyken bitti bildiriminde (kayıt kartında) **Gönder** düğmesi çıkar.
  Gönderirken ilerleme yüzde olarak görünür; olmazsa düğme **Tekrar dene** olur.
- Otomatik gönderim açıksa kayıt biter bitmez gönderilir.
- Sunucu bir bağlantı verirse kartta *bağlantıyı kopyala* çıkar ve düğme **Bağlantı** olur;
  tıklamak bağlantıyı panoya kopyalar.
- Kart kapanmışsa sonuç tepside bildirim olarak gösterilir.

#### MinIO / S3

| Alan | Açıklama |
|---|---|
| **Uç nokta** | Sunucu adresi, ör. `https://minio.ornek.com` |
| **Kova** | Videoların gideceği kova (bucket), ör. `videolar` |
| **Erişim anahtarı** | Access key |
| **Gizli anahtar** | Secret key (şifreli saklanır) |
| **Bölge** | Varsayılan `us-east-1` (MinIO için de `us-east-1`) |
| **Klasör öneki** | İsteğe bağlı, ör. `ekran/` |
| **Genel adres** | İsteğe bağlı. Girilirse bağlantı `<genel adres>/<dosya>`; girilmezse 7 gün geçerli imzalı bağlantı |

Path-style adresleme ve AWS Signature V4 kullanılır. AWS S3, Cloudflare R2, Backblaze B2 gibi S3
uyumlu servislerle de çalışır. **Bağlantıyı dene** kovaya ulaşılabildiğini denetler.

#### SFTP

| Alan | Açıklama |
|---|---|
| **Sunucu** | ör. `sunucu.ornek.com` |
| **Port** | Varsayılan `22` |
| **Kullanıcı** | Sunucudaki kullanıcı adı |
| **Uzak klasör** | İsteğe bağlı, ör. `/srv/videolar` |
| **Özel anahtar** | İsteğe bağlı anahtar dosyası |
| **Genel adres** | İsteğe bağlı, ör. `https://ornek.com/videolar` |

- Windows'un OpenSSH istemcisi (`scp.exe`) kullanılır.
- **Yalnız anahtarla giriş**: parola sorulmaz ve saklanmaz.
- Anahtar dosyası boşsa ssh-agent ve `~/.ssh` anahtarları denenir.
- Sunucu anahtarı ilk bağlantıda `known_hosts`'a kaydedilir.
- "Genel adres" girilirse bağlantı `<genel adres>/<dosya>`.
- **Bağlantıyı dene** sunucuya girip uzak klasöre geçmeyi dener.

#### Webhook (n8n)

| Alan | Açıklama |
|---|---|
| **Adres** | ör. `https://n8n.ornek.com/webhook/ekran` |
| **Belirteç** | İsteğe bağlı. `Authorization` başlığı olarak gider; tek kelimeyse başına `Bearer` eklenir (şifreli saklanır) |

**Bağlantıyı dene** küçük bir JSON (`{"event": "test"}`) gönderir. Otomatik gönderim kapalıyken
bitti bildiriminde **Gönder** düğmesi çıkar.

Video `multipart/form-data` ile POST edilir:

| Alan | İçerik |
|---|---|
| `data` | video dosyası (n8n'de ikili veri `data` adıyla gelir) |
| `event` | `recording` |
| `filename`, `size`, `duration`, `created_at`, `app` | dosya adı, bayt, saniye, ISO 8601 zaman, `ekran <sürüm>` |

Sunucu JSON ile `{"url": "https://..."}` (ya da `link` / `shareUrl`) döndürürse bildirimde
"bağlantıyı kopyala" çıkar.

**n8n'de akış kurmak:**

1. **Webhook** düğümü ekle (HTTP Method: POST).
2. Webhook düğümünde "Respond" seçeneğini "Using 'Respond to Webhook' Node" yap.
3. Videoyu istediğin yere yükleyen düğümü ekle (S3, Drive, Nextcloud…).
4. **Respond to Webhook** ile `{"url": ...}` döndür.
5. Test adresi (`/webhook-test/`) yalnız n8n'de "Listen for test event" açıkken çalışır; kalıcı
   kullanımda akışı etkinleştirip `/webhook/` adresini kullan.

#### Gizli bilgilerin saklanması

Webhook belirteci ve S3 gizli anahtarı `ayarlar.json` dosyasında **Windows DPAPI ile şifreli**
saklanır. Şifre Windows kullanıcı hesabına bağlıdır; dosya başka bir hesaba ya da bilgisayara
kopyalanırsa çözülemez ve yeniden girilmesi gerekir.

### Sunucu tarafı yardımcılar (SFTP için)

Videoları SFTP ile bir Linux sunucuya gönderiyorsan, depodaki
[`extras/sunucu`](../extras/sunucu/README.md) klasöründe sunucuda çalışan iki küçük betik var.
Root, n8n ya da Docker gerekmez; yalnız `bash`, `curl`, `jq` ve cron.

| Betik | Ne yapar |
|---|---|
| `ekran-telegram.sh` | Klasöre düşen yeni `.mp4` / `.gif` / `.png` dosyasını dakikada bir Telegram'a gönderir. 50 MB üstünde dosya yerine sunucudaki yolunu yazar. Aynı dosyayı iki kez göndermez. |
| `ekran-temizlik.sh` | 30 günden eski dosyaları siler (`EKRAN_KEEP_DAYS` ile değişir). Alt klasörlere dokunmaz; saklanacakları `arsiv/` altına taşı. `--dene` yalnız listeler. |

Betikler varsayılan olarak `~/ekran-videolar` klasörüne bakar (`EKRAN_DIR` ile değişir). Kurulum ve
Telegram botu adımları [extras/sunucu/README.md](../extras/sunucu/README.md) dosyasında.

---

## 10. Komut satırı

Kayıtları betiklerden, zamanlanmış görevlerden ya da test otomasyonundan almak için.

- Kurulu pakette: `ekran-cli.exe` (`%LOCALAPPDATA%\Programs\ekran\ekran-cli.exe`).
- Taşınabilir pakette: klasördeki `ekran-cli.exe`.
- Geliştirme ortamında: `.\.venv\Scripts\ekran.exe` (tepsi uygulaması: `.\.venv\Scripts\ekran-gui.exe`).

Aşağıdaki örneklerde `ekran-cli` yazıyor; geliştirme ortamında `ekran` olarak çalıştır.
Her komutun ayrıntılı yardımı: `ekran-cli <komut> --help`.

| Komut | İş |
|---|---|
| `record` | Ekranı kaydet |
| `shot` | Ekran görüntüsü al (PNG) |
| `trim` | Videonun başını / sonunu kes |
| `gif` | Videodan GIF üret |
| `guide` | Tıklamalardan adım adım rehber üret |
| `share` | Bir videoyu paylaşım hedefine gönder |
| `doctor` | Ortamı denetle (FFmpeg, monitörler, kodlayıcı, mikrofonlar) |

### record: kaydet

```powershell
ekran-cli record --duration 10
```

- `--duration SN`: kaç saniye kaydedileceği. Verilmezse `Ctrl+C` ile durur.
- `-o DOSYA`: çıktı dosyası. Verilmezse ayarlardaki kayıt klasörü ve dosya adı kalıbı kullanılır.
- Ne kaydedilecek (birini seç; varsayılan birincil monitörün tamamı):
  - `--fullscreen`: birincil monitör,
  - `--monitor N`: N numaralı monitör (numaralar `ekran-cli doctor` çıktısında),
  - `--window "Not Defteri"`: pencere; tam başlık ya da başlığın bir parçası (büyük/küçük harf fark
    etmez). Bulunamazsa açık pencereler listelenir.
  - `--region X,Y,G,Y`: alan (x, y, genişlik, yükseklik; masaüstü koordinatı).
- Ses: `--audio none|mic|system|both` (varsayılan `system`: sistem sesi açık, mikrofon kapalı).
  Mikrofonu adıyla seçmek için `--mic "AD"`; aygıt listesi `ekran doctor` çıktısında.
- `--fps N`: kare/sn (varsayılan: yönteme göre 30 ya da 15).
- `--backend auto|ddagrab|gdigrab` ve `--encoder auto|h264_nvenc|h264_qsv|h264_amf|libx264`:
  yakalama yöntemi ve kodlayıcı (normalde `auto` bırak).
- `--share`: kayıt bitince videoyu gönder (aşağıya bak).

Örnekler:

```powershell
ekran-cli record --duration 60 --audio both --share     # 60 sn kaydet, bitince gönder
ekran-cli record --region 0,0,1280,720 -o demo.mp4       # alan kaydı
ekran-cli record --window "Visual Studio Code" -o d.mp4 # pencere kaydı
```

### shot: ekran görüntüsü

`ekran shot [-o dosya.png]` birincil monitörü alır; `--monitor N`, `--region X,Y,G,Y` ya da `--all`
(bütün monitörler tek görüntüde). `-o` verilmezse ayarlardaki klasör ve ad kalıbı kullanılır.

```powershell
ekran-cli shot --all -o masaustu.png
```

### trim: kırpma

`ekran trim DOSYA --start 2 --end 1:30` ya da `--cut-end 3` (sondan 3 sn). Zamanlar saniye (`2`) ya
da dakika:saniye (`1:05.5`) olabilir. Çıktı varsayılan olarak `<ad>_kirpik.mp4`; `-o` ile değişir.

```powershell
ekran-cli trim demo.mp4 --start 2 --cut-end 3            # baştan 2, sondan 3 sn kes
```

### gif: GIF

`ekran gif DOSYA [--fps 10] [--width 960] [-o çıktı.gif]`. Varsayılan videonun yanına `.gif`;
küçük video büyütülmez.

```powershell
ekran-cli gif demo.mp4 --fps 15 --width 640
```

### guide: rehber

`ekran guide DOSYA [-o klasör] [--speech] [--model base|small] [--language auto|tr|en]`
(videonun yanında `<ad>.steps.json` olmalı; tepsi uygulamasıyla *Rehber için adımları kaydet*
açıkken kaydedilir). Düzenleme penceresi açılmaz; bütün adımlarla doğrudan `<ad>_rehber\`
klasörünü yazar. `--speech` konuşmayı adımların altına yazar ve `altyazi.srt` koyar.

### speech-model: yazıya dökme modelini indir

`ekran speech-model [base|small]`: modeli bir kez indirir (base 148 MB, small 488 MB); zaten
varsa yalnız yolunu yazar.

### share: paylaşma

`record ... --share` ya da var olan bir dosya için `ekran share DOSYA`.

- Hedef ayarlardan alınır (Ayarlar'da *Paylaşımı aç* işaretli olmasa da çalışır).
- `--url ADRES` verilirse o webhook'a gönderilir; `--token BELİRTEÇ` ile belirteç verilir
  (boş vermek belirteci kapatır).

```powershell
ekran-cli share demo.mp4
```

### doctor: ortamı denetle

```powershell
ekran-cli doctor
```

Sürümü, FFmpeg'i, kayıt klasörünü, monitörleri (numaralarıyla), kullanılacak kodlayıcıyı ve
mikrofonları listeler. Bir sorun olduğunda ilk bakılacak yer burasıdır.

---

## 11. Ayarlar başvurusu

Tepside **Ayarlar…** penceresinin iki sekmesi vardır: **Genel** ve **Paylaşım**. Değişiklikler
**Kaydet**'e basınca geçerli olur; **İptal** hiçbir şeyi değiştirmez. Dil değişikliği için uygulamayı
yeniden başlatmak gerekir.

Ayarlar `ayarlar.json` dosyasında saklanır (bkz. [Dosyalar nerede?](#13-dosyalar-nerede)). Tabloda
son sütun, dosyadaki adıdır.

### Genel sekmesi

| Bölüm | Ayar | Ne işe yarar | Varsayılan | `ayarlar.json` |
|---|---|---|---|---|
| (üstte) | **Dil / Language** | Arayüz dili: *Windows'un dili*, *Türkçe*, *English*. Yeniden başlatınca geçerli. | Windows'un dili | `language` |
| Kayıt yeri ve adı | Kayıt klasörü (**Değiştir…**) | Videoların ve ekran görüntülerinin kaydedileceği klasör. | `Videolar\ekran` | `output_dir` |
| Kayıt yeri ve adı | **Dosya adı** | Ad kalıbı: `{tarih}`, `{saat}`, `{yil}`, `{ay}`, `{gun}`. | `ekran_{tarih}_{saat}` | `name_template` |
| Kayıt yeri ve adı | **Kayıt bitince ad sor** | Kayıt kartı ad kutusu açık gelir. Otomatik gönderim açıksa açılmaz. | Kapalı | `ask_name` |
| Kayıt yeri ve adı | **Tepsi simgesine tek tıkla kaydı başlat/durdur** | Kapalıyken sol tık menüyü açar. | Kapalı | `click_records` |
| Kalite | **Düşük / Orta / Yüksek** | Düşük: küçük dosya, ince yazılar biraz bulanıklaşabilir. Orta: önerilen. Yüksek: en net, dosya yaklaşık 2 kat büyük. | Orta | `quality` |
| Kalite | **Kare hızı** | *Otomatik (önerilen)*, *15 kare/sn (eski bilgisayarlar)*, *30 kare/sn*, *60 kare/sn (güçlü ekran kartı)*. Otomatik: ekran kartıyla yakalamada 30, yedek yöntemde 15. | Otomatik | `fps` |
| Kalite | **GIF** (kare hızı) | 5 / 10 / 15 / 20 kare/sn. Az kare küçük dosya, çok kare akıcı ama büyük GIF. | 10 kare/sn | `gif_fps` |
| Kalite | **GIF** (genişlik) | en fazla 480 / 640 / 960 / 1280 px. Küçük video büyütülmez. | en fazla 960 px | `gif_width` |
| Kalite | **Geri sayım** | *Yok, hemen başla*, *3 saniye*, *5 saniye*, *10 saniye*. | Yok | `countdown` |
| Kısayollar | **Tam ekran kaydı başlat / durdur** | | `Ctrl+Shift+R` | `hotkey` |
| Kısayollar | **Alan seçip kaydet** | Kayıttayken durdurur. | `Ctrl+Shift+A` | `region_hotkey` |
| Kısayollar | **Pencere seçip kaydet** | Kayıttayken durdurur. | `Ctrl+Shift+E` | `window_hotkey` |
| Kısayollar | **Ekran görüntüsü al (alan seç)** | | `Ctrl+Shift+4` | `shot_hotkey` |
| Kısayollar | **Kaydı duraklat / sürdür** | | `Ctrl+Shift+F9` | `pause_hotkey` |
| Kısayollar | **Kayıtta ekrana çiz** | | `Ctrl+Shift+F8` | `draw_hotkey` |
| Ses | (liste) | *Sistem sesi*, *Mikrofon*, *Sistem sesi + mikrofon*, *Ses yok*. | Sistem sesi | `audio` |
| Kayıtta göster | **Tuşlar** | *Gösterme*, *Yalnız kısayollar (Ctrl+C, Enter, Esc…)*, *Tüm tuşlar*. Videoya girer. | Gösterme | `show_keys` |
| Kayıtta göster | **Fare tıklamalarını göster** | Tıklanan yerde halka (sol mavi, sağ turuncu). Videoya girer. | Kapalı | `show_clicks` |
| Kayıtta göster | **Rehber için adımları kaydet** | Tıklamaları ve kısayolları videonun yanına yazar; kartta **Rehber** çıkar. Düz yazılan metin kaydedilmez. | Kapalı | `record_steps` |
| Kayıtta göster | **Konuşmayı yazıya dök (adım açıklamalarına)** | Rehberde her adımın altına o adımda söyleneni yazar (yerel whisper.cpp). | Kapalı | `speech` |
| Kayıtta göster | Model | Hızlı (temel) 148 MB / Daha doğru (küçük) 488 MB | Hızlı (temel) | `speech_model` (`base` / `small`) |
| Kayıtta göster | Dil | Dil: otomatik / Türkçe / English | Dil: otomatik | `speech_language` (`auto` / `tr` / `en`) |
| Kayıtta göster | **Fare imlecini göster** | İmleç videoda görünsün. | Açık | `show_cursor` |
| Kayıtta göster | **Kamera** | *Kapalı*, *İlk bulunan kamera* ya da kamera adı. | Kapalı | `camera` |
| Kayıtta göster | Kamera boyutu | *Küçük*, *Orta*, *Büyük*. | Orta | `camera_size` |
| Başlangıç | **Windows açılınca başlat** | Oturum açınca ekran kendiliğinden açılır. Yalnız kurulu ya da taşınabilir pakette (`ekran.exe`) kullanılabilir. | Kapalı (kurulumda seçilebilir) | Windows kayıt defteri (`HKCU\...\Run`) |
| Başlangıç | **Yeni sürüm çıkınca haber ver** | Günde en fazla bir kez GitHub'a son sürüm numarasını sorar. | Açık | `update_check` |

**Kısayol değiştirmek:**

1. Kısayolun yanındaki düğmeye tıkla. Düğmede *Tuşlara bas… (Esc: vazgeç)* yazar.
2. Yeni birleşime bas. En az bir değiştirici (Ctrl, Shift, Alt, Win) ve bir harf, rakam ya da
   F1-F24 tuşu olmalı.
3. Kısayollar birbirinden farklı olmalı.
4. **Kaydet**'e bas.

### Paylaşım sekmesi

| Ayar | Ne işe yarar | Varsayılan | `ayarlar.json` |
|---|---|---|---|
| **Paylaşımı aç** | Paylaşımı açar. Kapalıyken hiçbir şey gönderilmez. | Kapalı | `share_enabled` |
| **Hedef** | *Webhook (n8n)*, *MinIO / S3*, *SFTP (scp)*. | Webhook (n8n) | `share_target` |
| Webhook: **Adres** | Webhook adresi. | boş | `webhook_url` |
| Webhook: **Belirteç** | İsteğe bağlı `Authorization` değeri (şifreli). | boş | `webhook_token` |
| S3: **Uç nokta** | Sunucu adresi. | boş | `s3_endpoint` |
| S3: **Kova** | Bucket adı. | boş | `s3_bucket` |
| S3: **Erişim anahtarı** | Access key. | boş | `s3_access_key` |
| S3: **Gizli anahtar** | Secret key (şifreli). | boş | `s3_secret_key` |
| S3: **Bölge** | Region. | `us-east-1` | `s3_region` |
| S3: **Klasör öneki** | Dosyaların önüne eklenecek klasör. | boş | `s3_prefix` |
| S3: **Genel adres** | Boşsa 7 gün geçerli imzalı bağlantı. | boş | `s3_public_url` |
| SFTP: **Sunucu** | Sunucu adı. | boş | `sftp_host` |
| SFTP: **Port** | SSH portu. | `22` | `sftp_port` |
| SFTP: **Kullanıcı** | Kullanıcı adı. | boş | `sftp_user` |
| SFTP: **Uzak klasör** | Sunucudaki hedef klasör. | boş | `sftp_dir` |
| SFTP: **Özel anahtar** | Anahtar dosyası; boşsa ssh-agent / `~/.ssh`. | boş | `sftp_key` |
| SFTP: **Genel adres** | Bağlantı için adres. | boş | `sftp_public_url` |
| **Kayıt bitince sormadan gönder** | Açıkken her kayıt kendiliğinden gönderilir; kapalıyken kartta **Gönder** çıkar. | Kapalı | `share_auto` |
| **Bağlantıyı dene** (düğme) | Hiçbir dosya yazmadan bağlantıyı sınar. | | |

`ayarlar.json` dosyasında ayrıca uygulamanın kendi kullandığı iki alan bulunur: `update_last` (son
sürüm denetiminin zamanı) ve `update_seen` (bildirimi gösterilmiş son sürüm). Bunlara dokunman
gerekmez.

---

## 12. Kısayollar

### Her yerde çalışan kısayollar

Bunlar, ekran tepsideyken hangi program önde olursa olsun çalışır. Hepsi
**Ayarlar → Genel → Kısayollar**'dan değiştirilebilir.

| Kısayol | İş |
|---|---|
| `Ctrl+Shift+R` | Tam ekran kaydı başlat / durdur (ayarda açılırsa tepsi simgesine sol tık da aynı) |
| `Ctrl+Shift+A` | Alan seçip kaydet; kayıttayken durdur |
| `Ctrl+Shift+E` | Pencere seçip kaydet; kayıttayken durdur |
| `Ctrl+Shift+4` | Alan seçip ekran görüntüsü al (PNG + pano) |
| `Ctrl+Shift+F9` | Kaydı duraklat / sürdür |
| `Ctrl+Shift+F8` | Kayıtta ekrana çizimi aç / kapat |

Geri sayım sürerken başlatma kısayoluna yeniden basmak geri sayımı iptal eder.

### Belli bir pencerede çalışan tuşlar

| Nerede | Tuş | İş |
|---|---|---|
| Alan / pencere seçimi | `Esc` ya da sağ tık | İptal |
| Alan / pencere seçimi | Tıklama (sürüklemeden) | O ekranın tamamı |
| Çizim kipi | `Esc` (her yerde) ya da sağ tık | Çizimden çık |
| Çizim kipi | `P` / `A` / `B` | Kalem / ok / kutu |
| Çizim kipi | `Ctrl+Z` | Geri al |
| Çizim kipi | `Delete` / `Backspace` | Bütün çizimleri sil |
| Kayıt kartı | `F2` | Yeniden adlandır |
| Kayıt kartında ad kutusu | `Enter` / `Esc` | Kaydet / vazgeç |
| Kırpma penceresi | `←` / `→` | Tutamacı onda bir saniye kaydır |
| Kırpma penceresi | `Shift+←` / `Shift+→` | Tutamacı bir saniye kaydır |
| Bulanıklaştırma penceresi | `Delete` / `Backspace` ya da sağ tık | Seçili kutuyu sil |
| Rehber düzenleme penceresi | `Delete` | Seçili adımı sil |
| Ayarlar, kısayol düğmesi | `Esc` | Kısayol değiştirmekten vazgeç |

---

## 13. Dosyalar nerede?

| Ne | Kurulu sürüm | Taşınabilir sürüm |
|---|---|---|
| Uygulama | `%LOCALAPPDATA%\Programs\ekran` | Zip'i açtığın klasör |
| Kayıtlar ve ekran görüntüleri | `Videolar\ekran` (Ayarlar'dan değişir) | Aynı |
| Ayarlar | `%APPDATA%\ekran\ayarlar.json` | `veri\ayarlar.json` |
| Günlük (log) | `%APPDATA%\ekran\ekran.log` | `veri\ekran.log` |
| Yazıya dökme modeli | `%APPDATA%\ekran\modeller\` | `veri\modeller\` |
| Lisans metinleri | Kurulum klasöründeki `licenses\` | Klasördeki `licenses\` |

`%APPDATA%` gibi bir yolu açmak için Dosya Gezgini'nin adres çubuğuna yazıp Enter'a basman yeterli.

Bir videonun yanında oluşabilecek dosyalar:

| Dosya | Ne zaman oluşur |
|---|---|
| `<ad>.mp4` | Kayıt |
| `<ad>.gif` | **GIF yap** |
| `<ad>_kirpik.mp4` | **Kırp** |
| `<ad>_gizli.mp4` | **Bulanıklaştır** |
| `<ad>.steps.json` | *Rehber için adımları kaydet* açıkken kayıt |
| `<ad>_rehber\` | **Rehber** (İngilizce arayüzde `<ad>_guide\`) |

Aynı adda dosya varsa yenisinin sonuna `_2`, `_3` eklenir; hiçbir dosyanın üstüne yazılmaz.

---

## 14. Gizlilik

- **Telemetri yok.** Hesap gerekmez.
- ekran ağa yalnız iki iş için çıkar:
  1. Paylaşımı açarsan, senin verdiğin adrese video göndermek için.
  2. Günde en fazla bir kez GitHub'a son sürümün numarasını sormak için (yalnız `ekran/<sürüm>`
     kimliğiyle; başka bilgi gönderilmez). **Ayarlar → Genel → Başlangıç → Yeni sürüm çıkınca haber
     ver** ile kapatılabilir.
- Webhook belirteci ve S3 gizli anahtarı diskte **DPAPI ile şifreli** durur. SFTP parolası hiç
  sorulmaz ve saklanmaz.
- **Tuş gösterimi**, *Yalnız kısayollar* kipinde düz yazılan harfleri göstermez; parolalar videoya
  girmez. *Tüm tuşlar* kipinde her şey görünür.
- **Rehber** için yalnız tıklamalar, kısayollar, tıklanan öğenin görünen adı ve pencere başlığı
  kaydedilir; düz yazılan metin ve metin kutularının içeriği hiçbir zaman kaydedilmez
  (bkz. [Rehberin gizliliği](#rehberin-gizliliği)).
- Kayıt çubuğu, alan çerçevesi, geri sayım ve çizim araç çubuğu videoya girmez. Kamera görüntüsü,
  tuş/tıklama gösterimi ve çizimler ise bilerek videoya girer.
- Bulanıklaştırmada kesin gizlilik için **Siyah kutu** kullan; orijinal video ayrı dosya olarak kalır.

---

## 15. Sorun giderme ve sık sorulan sorular

**Kısayola basınca hiçbir şey olmuyor.**
Açılışta "… kısayolu başka bir uygulama tarafından kullanılıyor" uyarısı çıktıysa o kısayolu başka
bir program almıştır. **Ayarlar → Genel → Kısayollar**'dan başka bir birleşim seç ya da tepsi menüsünü
kullan. Simge tepside yoksa ekran çalışmıyordur; Başlat menüsünden aç.

**SmartScreen uyarısı çıkıyor.**
Uygulama henüz imzalı değil. **Ek bilgi → Yine de çalıştır** (bkz. [Kurulum](#windows-bilgisayarınızı-korudu-uyarısı-smartscreen)).

**Videoda ses yok.**
- Tepside **Ses** alt menüsünde doğru seçeneğin işaretli olduğuna bak.
- Mikrofonlu seçenekte *(mikrofon bulunamadı)* yazıyorsa Windows mikrofon görmüyor.
- Mikrofonu kayıtta sessize almış olabilirsin; çubuktaki etikette *Sessiz* yazar.
- `ekran-cli doctor` ile mikrofon listesine bak.
- Bilgisayar çok yoğunken (işlemci %100) sistem sesinde sessiz boşluklar olabilir; bkz. [Bilinen sınırlar](#16-bilinen-sınırlar).

**Video kesik kesik / takılıyor.**
Eski ekran kartlarında ekran kartıyla yakalama çalışmaz; ekran yedek yönteme geçer ve 15 kare/sn
kaydeder. **Ayarlar → Kalite → Kare hızı**'nı *Otomatik* bırak ya da *15 kare/sn* seç; kaliteyi
*Düşük* yapmak da yükü azaltır. `ekran-cli doctor` hangi yöntemin ve kodlayıcının kullanıldığını gösterir.

**Dosya çok büyük.**
**Ayarlar → Kalite**'yi *Düşük* yap, ya da yalnız gereken alanı kaydet (`Ctrl+Shift+A`).

**GIF çok büyük.**
Önce videoyu **Kırp**, sonra **Ayarlar → Kalite → GIF**'ten kare hızını ve genişliği düşür.

**Kayıt kartı kapandı; kırpmak / GIF yapmak istiyorum.**
Kart birkaç saniye sonra kapanır; fareyi üstünde tutarsan açık kalır. Kapandıktan sonra aynı işleri
komut satırıyla yapabilirsin: `ekran-cli trim`, `ekran-cli gif`, `ekran-cli guide`, `ekran-cli share`.

**Yeniden adlandıramıyorum.**
Gönderme ya da GIF sürerken ad değiştirilemez; iş bitince dene. Video başka bir programda açıksa
kapat. Aynı adda dosya varsa başka bir ad seç.

**Kartta Rehber düğmesi yok.**
Kayıt, *Rehber için adımları kaydet* açıkken yapılmamış ya da kayıtta hiç tıklama / kısayol yok.
Ayarı açıp yeniden kaydet.

**Rehberde adımın adı yalnız "Tıkla".**
O program öğe adını Windows'a bildirmiyor. Düzenleme penceresinde **Adım başlığı**'nı kendin yaz.

**Rehberde işaret yanlış yerde.**
Pencere kaydında pencere kayıt sırasında taşındıysa konumlar kayar. Pencereyi kayıt boyunca yerinde
tut ya da alan / tam ekran kaydı kullan.

**Çizim kipinden çıkamıyorum.**
`Esc`'e bas (hangi pencere önde olursa olsun çalışır), tuvale sağ tıkla, araç çubuğunda **Bitti**'ye
bas ya da `Ctrl+Shift+F8`.

**Kamera açılmıyor.**
Kamera başka bir uygulamada açık olabilir. **Ayarlar → Kamera** listesinde kameranın göründüğüne bak;
*(kamera bulunamadı)* yazıyorsa Windows kamerayı görmüyor. Kamera açılamazsa kayıt kamerasız sürer.

**Paylaşım çalışmıyor.**
**Ayarlar → Paylaşım → Bağlantıyı dene** ile hata mesajına bak. Hata kartta da yazar; **Tekrar dene**
ile yeniden gönder. n8n'de test adresi (`/webhook-test/`) yalnız "Listen for test event" açıkken
çalışır. Ayarları başka bir bilgisayardan kopyaladıysan belirteci ve gizli anahtarı yeniden gir.

**Hata ayrıntısını nerede görürüm?**
Günlük dosyası: `%APPDATA%\ekran\ekran.log` (taşınabilir sürümde `veri\ekran.log`). Bir hata
bildirirken bu dosyayı ve `ekran-cli doctor` çıktısını eklemek işe yarar.

**Ayarları sıfırlamak istiyorum.**
ekran'dan çık, `ayarlar.json` dosyasını sil ve ekran'ı yeniden aç; bütün ayarlar varsayılana döner.

### Günlük dosyası

Uygulama olanları `ekran.log` dosyasına yazar. Sorun bildirirken ilgili satırları paylaşmak çoğu zaman
yeter; aşağıdaki komutlar PowerShell'e olduğu gibi yapıştırılır.

**Günlük nerede?** Kurulu sürümde `%APPDATA%\ekran\ekran.log`; taşınabilir pakette exe'nin yanındaki
`veri\ekran.log`. Dosya 1 MB'a gelince döner: eskileri `ekran.log.1` ve `ekran.log.2` olur.
Ayarlar penceresindeki **Günlüğü göster** düğmesi dosyayı Gezgin'de seçili açar.

```powershell
# Son 40 satır
Get-Content "$env:APPDATA\ekran\ekran.log" -Tail 40

# Yalnızca hatalar ve uyarılar (son 20)
Select-String -Path "$env:APPDATA\ekran\ekran.log" -Pattern " (ERROR|WARNING) " | Select -Last 20 | % Line

# Belirli bir gün ve saat aralığı (örnek: 17 Aralık 08:30-08:39)
Select-String -Path "$env:APPDATA\ekran\ekran.log" -Pattern "2026-12-17 08:3" | % Line

# Bir hatanın ayrıntısı: eşleşen satır ve altındaki 25 satır (hata izi + FFmpeg çıktısı)
Select-String -Path "$env:APPDATA\ekran\ekran.log" -Pattern "Kayıt durdurulamadı" -Context 0,25 |
  Select -Last 1 | % { $_.Line; $_.Context.PostContext }

# Eski günlük dosyalarında da ara (ekran.log, ekran.log.1, ekran.log.2)
Select-String -Path "$env:APPDATA\ekran\ekran.log*" -Pattern "ERROR" | Select -Last 20 | % Line

# Günlüğü kopyalayıp göndermek için masaüstüne al
Copy-Item "$env:APPDATA\ekran\ekran.log" "$env:USERPROFILE\Desktop\ekran-log.txt"
```

Hata ayıklama için sistem özeti: `ekran-cli doctor` (kodlayıcı, monitör ve ses aygıtlarını listeler).

### Kayıt klasörünü açınca Gezgin donuyor

Genellikle klasörde yarım kalmış, oynatılamayan bir `.mp4` vardır; Gezgin küçük resim ya da özellik
okurken takılır. 0.6.2'den itibaren uygulama hatayla kesilen kayıttan kalan bozuk dosyayı kendisi siler.
Eski bir kalıntıyı bulmak için:

```powershell
# Klasördeki dosyalar ve tam boyutları (birkaç KB'lık .mp4 şüphelidir)
Get-ChildItem "$env:USERPROFILE\Videos\ekran" | Sort Length | Select Name, Length, LastWriteTime
```

Şüpheli dosyayı silmeden masaüstüne taşıyıp klasörü yeniden aç; donma geçtiyse sebep oydu.
Bu bir daha olursa klasöre sağ tık → Özellikler → Özelleştir → **Genel öğeler** de küçük resimleri kapatır.

### Kısa kayıt hata veriyor

Kaydı başlatıp ilk saniyede durdurmak, sistem sesi henüz akmaya başlamadığı için FFmpeg'in ses kodlayıcıyı
açamayıp hata vermesine yol açabiliyordu (`Could not open encoder before EOF`). Uygulama artık durdurmadan önce
sesin başlamasını (en çok 6 sn) bekler; ses hiç akmazsa sessizlik yazarak videoyu kurtarır. Durdurma bu yüzden
bir iki saniye gecikebilir. Yine de hata alırsan ve günlükte `Kayıt durdurulamadı` görürsen yukarıdaki
*Bir hatanın ayrıntısı* komutunun çıktısını `ekran-log.txt` ile birlikte bildir.

### Kayıt başlayamıyor

FFmpeg kayıt başlar başlamaz kapanırsa ekran kendiliğinden daha uyumlu ayarlarla (yazılım kodlayıcı, gdigrab)
yeniden dener; o da olmazsa sessiz kaydeder ve bunu bildirir. Bu kip uygulama kapanana kadar sürer. Hiçbiri
olmazsa hata penceresi açılır; **Günlük dosyasını göster** düğmesi `ekran.log` dosyasını gösterir.

---

## 16. Bilinen sınırlar

- **Yalnız Windows 10 / 11, 64 bit.** Linux ve macOS sürümü yok.
- **Kod imzası yok:** ilk çalıştırmada SmartScreen uyarısı çıkabilir.
- **"Tam ekran" birincil monitördür.** Diğer monitörleri kaydetmek için alan kaydı ya da komut
  satırında `--monitor N` kullan.
- **Pencere kaydı pencereyi izlemez:** pencere taşınırsa kaydedilen alan yerinde kalır; rehberdeki
  tıklama konumları da kayar.
- **Eski ekran kartlarında** ekran kartıyla yakalama çalışmaz; yedek yöntemle kayıt en fazla
  yaklaşık 15 kare/sn olur.
- **Bilgisayar çok yoğunken** (işlemci %100, bellek az) sistem sesi gecikebilir; boşluklar sessizlikle
  doldurulur, görüntü kaybolmaz.
- **Gizleme yalnız kayıttan sonra yapılır;** orijinal video önce diske yazılır.
- **Kırpma videoyu yeniden kodlar** (kare doğruluğu için); çok uzun videolarda biraz sürebilir.
- **S3'e 5 GB'tan büyük dosya** gönderilemez (çok parçalı yükleme yok).
- **SFTP gönderiminde ilerleme** yüzdesi gösterilmez (%0'dan %100'e atlar).
- **Kayıt kartı kapandıktan sonra** o video için kırpma, GIF, bulanıklaştırma ve rehber düğmelerine
  arayüzden yeniden ulaşılamaz; komut satırı kullanılabilir (bulanıklaştırma hariç).
- **Rehberde öğe adları** yalnız adlarını Windows'a bildiren programlarda çıkar.
- **Çizim kipindeyken `Esc`** ekran'a gider; o sırada başka bir programda `Esc` kullanılamaz.
- **Uygulama kendini güncellemez;** yeni sürümü indirip kurman gerekir.
