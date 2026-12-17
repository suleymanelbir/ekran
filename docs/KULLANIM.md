# ekran kullanım kılavuzu

[← README](../README.md)

## Tepsi uygulaması

Kurulumdan sonra Başlat menüsünden **ekran**'ı aç; simgesi saat yanındaki tepside durur.
Geliştirme ortamında: `.\.venv\Scripts\ekran-gui.exe`.

- `Ctrl+Shift+R` ya da tepsi menüsünde **Tam ekranı kaydet**: tam ekran kaydını başlat / durdur. Simgeye sol tık
  menüyü açar; Ayarlar'da **Tepsi simgesine tek tıkla kaydı başlat/durdur** açılırsa sol tık doğrudan kaydeder.
- `Ctrl+Shift+A` ya da tepside **Alan kaydet**: ekran kararır, kaydedilecek alanı fareyle seç
  (tıklamak o ekranın tamamını seçer, Esc iptal eder). Kayıttayken aynı kısayol durdurur.
- `Ctrl+Shift+E` ya da tepside **Pencere kaydet**: imlecin altındaki pencere aydınlanır; tıklanan
  pencere öne gelir ve alanı kaydedilir (boş yere tıklamak o ekranın tamamı). Pencere kayıt
  sırasında taşınırsa alan yerinde kalır.
- `Ctrl+Shift+4` ya da tepside **Ekran görüntüsü al**: alanı fareyle seç (tıklamak o ekranın tamamı, Esc
  iptal). Görüntü kayıt klasörüne PNG olarak yazılır ve panoya kopyalanır; bir yere yapıştırabilirsin.
  Bildirime tıklamak dosyayı klasörde gösterir. Fare imleci görüntüye girmez.
- Kayıt sürerken ekranın üstünde süre ve **Durdur** düğmesi olan bir çubuk durur
  (sürüklenebilir, videoya girmez). **Duraklat** düğmesi (ya da tepside *Kaydı duraklat*, ya da `Ctrl+Shift+F9`) kaydı
  durdurmadan ara verdirir; sayaç durur, **Sürdür** ile devam edilir. Durdurunca parçalar kalite kaybı
  olmadan tek dosyada birleşir. Mikrofonu sessize aldıysan sürdürünce de sessiz kalır.
- Kayıt bitince sağ altta: **Klasörü aç**, **Kopyala** (videoyu panoya dosya olarak koyar);
  dosya adına tıklamak videoyu açar. **Yeniden adlandır** (ya da kart seçiliyken `F2`): ad bir kutuya
  dönüşür, yaz ve Enter'a bas (Esc vazgeçer). Uzantı korunur, Windows'un kabul etmediği karakterler `_`
  olur, aynı adda dosya varsa üzerine yazılmaz. GIF, bulanıklaştırma ve gönderme yeni adla çalışır. Altta **GIF yap**: videonun yanına aynı adla `.gif`
  (varsayılan 10 kare/sn, en fazla 960 px; Ayarlar → GIF'ten değişir; videonun kendi renklerinden paletle).
  Uzun videoda (300 kareden fazla) önce uyarır: *yine de yap* ya da *önce kırp*.
  **Kırp**: zaman çubuğundaki iki tutamaçla başlangıç ve bitişi seç (önizlemede o anın karesi; ←/→ onda bir,
  Shift ile bir saniye); seçilen aralık kare doğruluğunda kesilip `<ad>_kirpik.mp4` olarak yazılır, ses korunur.
  **Rehber** (Ayarlar → Genel → *Rehber için adımları kaydet* açıkken kaydedilen videolarda): her tıklama ve
  kısayol için tıklanan yeri işaretli bir ekran görüntüsü ve açıklama çıkar; videonun yanında `<ad>_rehber\`
  klasörüne `index.html` (videoyla birlikte, her adımın ▶ düğmesi videonun o anına atlar, yazdırılabilir)
  ve `rehber.md` yazılır. Kayıt sırasında yalnız tıklamalar ve kısayollar (Ctrl/Alt/Win ile, Enter, Esc, Tab,
  Del, F tuşları) videonun yanındaki `<ad>.steps.json` dosyasına yazılır; düz yazılan metin (parolalar dahil)
  hiçbir zaman kaydedilmez. Duraklatılan aralıktaki ve kaydedilen alanın dışındaki tıklamalar atlanır.
  Komut satırı: `ekran trim DOSYA --start 2 --end 1:30` ya da `--cut-end 3` (sondan 3 sn).
  **Bulanıklaştır**: videonun bir karesi üzerinde gizlenecek alanları sürükleyerek seç
  (Bulanık / Pikselli / Siyah kutu) ve `<ad>_gizli.mp4` yazılır. Seçili kutunun köşe ve kenar
  tutamaçlarıyla boyutu değişir. Kutu varsayılan olarak videonun tamamında; kaydırıcıyı istediğin
  saniyeye getirip **Buradan başlasın** / **Burada bitsin** ile yalnız o aralığa sınırlanır (**Tüm video**
  geri alır). O karede etkin olmayan kutu soluk görünür. İstersen orijinal Geri Dönüşüm Kutusu'na taşınır. Bulanık etki çok küçük yazılarda
  tahmin edilebilir kalabilir; kesin gizlilik için Siyah kutu önerilir.
- **Dosya adı**: varsayılan `ekran_2026-12-14_10-30-05.mp4`. Ayarlar → Kayıt yeri ve adı → **Dosya adı**
  kalıbıyla değiştirilebilir: `{tarih}` 2026-12-14, `{saat}` 10-30-05, `{yil}`, `{ay}`, `{gun}`
  (ör. `toplanti_{tarih}`). Aynı ad varsa sonuna `_2`, `_3` eklenir. **Kayıt bitince ad sor** açıksa
  kart ad kutusu hazır açılır. Komut satırında: `ekran record -o "C:\Videolar\demo.mp4"`.
- **Geri sayım** (Ayarlar → Geri sayım: 3 / 5 / 10 sn; varsayılan kapalı): kayıt başlamadan önce kaydedilecek
  alanın ortasında 3-2-1 çıkar; videoya girmez. Sayaca tıklamak ya da kısayola yeniden basmak iptal eder.
- Tepside **Ayarlar…**: kayıt klasörü ve dosya adı, kalite (Düşük/Orta/Yüksek), kare hızı (Otomatik/15/30/60), geri sayım,
  kısayollar, ses, kayıtta tuş/tıklama, kamera ve fare imleci gösterimi, rehber için adım kaydı,
  **Windows açılınca başlat**;
  **Paylaşım** sekmesinde webhook, MinIO / S3 ya da SFTP.
- **Tuş ve tıklama gösterimi** (Ayarlar → Kayıtta göster; varsayılan kapalı): basılan kısayol kayıt
  alanının alt ortasında belirir (aynı tuş tekrarlanınca "×2"), tıklanan yerde halka çıkar (sol mavi,
  sağ turuncu). İkisi de videoya girer. "Yalnız kısayollar" kipi Ctrl/Alt/Win birleşimlerini ve
  Enter, Esc, F tuşları, oklar gibi özel tuşları gösterir; düz yazılan harfler ve AltGr karakterleri
  (ör. `@`) gösterilmez, böylece parolalar videoya girmez. "Tüm tuşlar" her şeyi gösterir.
- **Kamera** (Ayarlar → Kayıtta göster → Kamera; varsayılan kapalı): kaydedilen alanın sağ alt köşesinde
  yuvarlak kamera görüntüsü; videoya girer. Kayıt sırasında sürükleyerek taşınır, fare tekerleğiyle
  büyür / küçülür, çift tıklayınca köşe değiştirir. Geri sayım başlarken açılır (ısınması kayda girmez),
  kayıt bitince kapanır. "İlk bulunan kamera" ya da adıyla belirli bir kamera seçilebilir; boyut
  Küçük / Orta / Büyük.
- **Ekrana çizim** (kayıt çubuğundaki kalem ya da `Ctrl+Shift+F8`): kaydedilen alanın üstüne kalem, ok ve
  kutu çizilir; 5 renk. Çizimler videoya girer, araç çubuğu girmez. Çizim kipinde fare tuvale gider;
  **Bitti** (ya da `Esc`) ile çıkınca çizimler ekranda kalır, tıklamalar yeniden uygulamalara geçer.
  Çizim kipinde: `P` kalem, `A` ok, `B` kutu, `Ctrl+Z` ya da sağ tık geri al, `Delete` temizle.
  Kayıt bitince çizimler silinir.
- Tepside **Hakkında**: sürüm, lisans, kaynak kod bağlantısı ve diğer projelerimiz.
  **Güncellemeleri denetle** düğmesi son sürümü hemen sorar.
- **Dil:** arayüz Türkçe ya da İngilizce. Varsayılan Windows'un dili; Ayarlar → Genel → **Dil / Language**
  (değişiklik uygulama yeniden başlatılınca geçerli olur). Komut satırı da aynı dili kullanır;
  `EKRAN_LANG=en` ortam değişkeni ikisini de zorlar.
- **Yeni sürüm bildirimi:** uygulama günde en fazla bir kez GitHub'a son sürümün numarasını sorar
  (`api.github.com`, yalnız `ekran/<sürüm>` tarayıcı kimliğiyle; başka bilgi gönderilmez). Yeni sürüm varsa
  bir kez bildirim çıkar ve tepsi menüsünde **Yeni sürüm: … · indir** satırı görünür; tıklamak indirme
  sayfasını açar. Uygulama kendini güncellemez. Kapatmak için: Ayarlar → Genel → Başlangıç →
  **Yeni sürüm çıkınca haber ver**.
- Uygulama tek kopya çalışır: ikinci kez açılınca yeni simge açılmaz, çalışan kopya
  açık penceresini öne getirir ya da hazır olduğunu bildirir.
- Sağ tık menüsü: **Ses** (sistem sesi / mikrofon / ikisi / ses yok), kayıt klasörü, çıkış.
  Ses seçimi `%APPDATA%\ekran\ayarlar.json` dosyasında saklanır. Mikrofon açıkken kayıt
  çubuğunda kırmızı **Mikrofon** etiketi ve canlı ses seviyesi görünür; etikete tıklamak mikrofonu
  kayıt sürerken sessize alır / açar. Kayıt sırasında kulaklık takılırsa sistem sesi yeni aygıta geçer. Günlük: `%APPDATA%\ekran\ekran.log`

### Paylaşım (webhook / n8n, MinIO / S3, SFTP)

Varsayılan kapalı. Tepside **Ayarlar… → Paylaşım**: hedef seç (Webhook, MinIO / S3, SFTP),
"Kayıt bitince sormadan gönder" ve **Bağlantıyı dene** (hiçbir dosya yazmadan sınar).
Otomatik gönderim kapalıyken bitti bildiriminde **Gönder** düğmesi çıkar; sunucu bir bağlantı
verirse bildirimde kopyalanabilir.

**MinIO / S3**: uç nokta (ör. `https://minio.ornek.com`), kova, erişim + gizli anahtar, bölge
(MinIO için `us-east-1`), isteğe bağlı klasör öneki. Path-style adresleme, AWS Signature V4.
"Genel adres" girilirse bağlantı `<genel adres>/<dosya>`, girilmezse 7 gün geçerli imzalı bağlantı.
AWS S3, Cloudflare R2, Backblaze B2 gibi S3 uyumlu servislerle de çalışır.

**SFTP**: Windows'un OpenSSH istemcisi (`scp.exe`) ile; yalnız anahtarla giriş (parola sorulmaz ve
saklanmaz). Anahtar dosyası boşsa ssh-agent ve `~/.ssh` anahtarları denenir. Sunucu anahtarı ilk
bağlantıda `known_hosts`'a kaydedilir. "Genel adres" girilirse bağlantı `<genel adres>/<dosya>`.

**Webhook**: adres, isteğe bağlı belirteç
(`Authorization` başlığı; tek kelimeyse `Bearer` eklenir) ve "Kayıt bitince sormadan gönder".
**Bağlantıyı dene** küçük bir JSON (`{"event": "test"}`) gönderir. Otomatik gönderim kapalıyken
bitti bildiriminde **Gönder** düğmesi çıkar.

Video `multipart/form-data` ile POST edilir:

| Alan | İçerik |
|---|---|
| `data` | video dosyası (n8n'de ikili veri `data` adıyla gelir) |
| `event` | `recording` |
| `filename`, `size`, `duration`, `created_at`, `app` | dosya adı, bayt, saniye, ISO 8601 zaman, `ekran <sürüm>` |

Sunucu JSON ile `{"url": "https://..."}` (ya da `link` / `shareUrl`) döndürürse bildirimde
"bağlantıyı kopyala" çıkar. n8n'de: **Webhook** düğümü (HTTP Method: POST) → videoyu istediğin
yere yükle (S3, Drive, Nextcloud…) → **Respond to Webhook** ile `{"url": ...}` döndür. Webhook
düğümünde "Respond" seçeneğini "Using 'Respond to Webhook' Node" yap. Test adresi (`/webhook-test/`)
yalnız n8n'de "Listen for test event" açıkken çalışır; kalıcı kullanımda akışı etkinleştirip
`/webhook/` adresini kullan.

Webhook belirteci ve S3 gizli anahtarı `ayarlar.json` dosyasında Windows DPAPI ile şifreli saklanır;
şifre Windows kullanıcı hesabına bağlıdır, dosya başka bir hesaba ya da bilgisayara kopyalanırsa
çözülemez ve yeniden girilmesi gerekir.

## Komut satırı

Kurulu pakette `ekran-cli.exe` (`%LOCALAPPDATA%\Programs\ekran\ekran-cli.exe`); geliştirme ortamında
`.\.venv\Scripts\ekran.exe`.

```powershell
.\.venv\Scripts\ekran.exe record --duration 10
```

Pencere: `--window "Not Defteri"`; tam başlık ya da başlığın bir parçası (büyük/küçük harf fark etmez).
Bulunamazsa açık pencereler listelenir.

Ses: `--audio none|mic|system|both` (varsayılan `system`: sistem sesi açık, mikrofon kapalı).
Mikrofonu adıyla seçmek için `--mic "AD"`; aygıt listesi `ekran doctor` çıktısında.

GIF: `ekran gif DOSYA [--fps 10] [--width 960] [-o çıktı.gif]`.

Rehber: `ekran guide DOSYA [-o klasör]` (videonun yanında `<ad>.steps.json` olmalı; tepsi uygulamasıyla
*Rehber için adımları kaydet* açıkken kaydedilir).

Ekran görüntüsü: `ekran shot [-o dosya.png]` birincil monitörü alır; `--monitor N`, `--region X,Y,G,Y`
ya da `--all` (bütün monitörler tek görüntüde).

Kırpma: `ekran trim DOSYA --start 2 --end 1:30` ya da `--cut-end 3` (sondan 3 sn).

Paylaşma: `record ... --share` ya da var olan bir dosya için `ekran share DOSYA`
(hedef ayarlardan; `--url` verilirse o webhook'a, `--token` ile).

```powershell
.\.venv\Scripts\ekran.exe doctor
```

## Sorun giderme ve günlük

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

Hata ayıklama için sistem özeti: `ekran doctor` (kodlayıcı, monitör ve ses aygıtlarını listeler).

### Kayıt klasörünü açınca Gezgin donuyor

Genellikle klasörde yarım kalmış, oynatılamayan bir `.mp4` vardır; Gezgin küçük resim ya da özellik
okurken takılır. 0.6.2'den itibaren uygulama hatayla kesilen kayıttan kalan bozuk dosyayı kendisi siler.
Eski bir kalıntıyı bulmak için:

```powershell
# Klasördeki dosyalar ve tam boyutları (birkaç KB'lık .mp4 şüphelidir)
Get-ChildItem "$env:USERPROFILE\Videos\ekran" | Sort Length | Select Name, Length, LastWriteTime
```

Şüpheli dosyayı silmeden masaüstüne taşıyıp klasörü yeniden açın; donma geçtiyse sebep oydu.
Bu bir daha olursa klasöre sağ tık → Özellikler → Özelleştir → **Genel öğeler** de küçük resimleri kapatır.

### Kısa kayıt hata veriyor

Kaydı başlatıp ilk saniyede durdurmak, sistem sesi henüz akmaya başlamadığı için FFmpeg'in ses kodlayıcıyı
açamayıp hata vermesine yol açabiliyordu (`Could not open encoder before EOF`). Uygulama artık durdurmadan önce
sesin başlamasını (en çok 6 sn) bekler; ses hiç akmazsa sessizlik yazarak videoyu kurtarır. Durdurma bu yüzden
bir iki saniye gecikebilir. Yine de hata alırsanız günlükte `Kayıt durdurulamadı` görürseniz yukarıdaki *Bir hatanın ayrıntısı* komutunun çıktısını
`ekran-log.txt` ile birlikte bildirin.
