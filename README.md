# ekran

Windows öncelikli, açık kaynak (MIT) ekran kaydedici. Python + FFmpeg + PySide6.

> Durum: erken sürüm (0.3.0). Tepsi uygulaması, alan ve pencere seçici, komut satırı, kurucu
> (setup.exe / portable zip), GIF, bulanıklaştırma, tuş/tıklama gösterimi ve paylaşım
> (webhook, MinIO / S3, SFTP), kırpma, duraklat / sürdür ve geri sayım çalışıyor.

## Kurulum

İndirme: [Releases](https://github.com/suleymanelbir/ekran/releases/latest) sayfasından
`ekran-<sürüm>-setup.exe` ya da `ekran-<sürüm>-portable.zip`. Windows 10/11, 64 bit.

`ekran-<sürüm>-setup.exe`: yönetici izni istemez, kullanıcı klasörüne kurar
(`%LOCALAPPDATA%\Programs\ekran`). Başlat menüsü kısayolu ve isteğe bağlı
"Windows açılınca başlat" seçeneği var. FFmpeg pakete gömülüdür.

`ekran-<sürüm>-portable.zip`: kurulumsuz; açıp `ekran.exe`'yi çalıştır. Ayarlar zip'in
açıldığı klasördeki `veri\` klasörüne yazılır.

Kaldırmak için: Ayarlar → Uygulamalar → ekran → Kaldır. Ayarların (`%APPDATA%\ekran`) silinmez.

### "Windows bilgisayarınızı korudu" uyarısı (SmartScreen)

setup.exe ve ekran.exe henüz kod imzalama sertifikasıyla imzalı değil. Bu yüzden Windows
SmartScreen ilk çalıştırmada "Windows bilgisayarınızı korudu" uyarısı gösterebilir. Bu,
dosyanın zararlı olduğu anlamına gelmez; yayıncısı doğrulanmamış ve henüz az indirilmiş
olduğunu gösterir. Devam etmek için **Ek bilgi** → **Yine de çalıştır**'a tıkla.

Dosyayı doğrulamak istersen Releases sayfasındaki SHA-256 özetiyle karşılaştır:

```powershell
Get-FileHash .\ekran-0.3.0-setup.exe -Algorithm SHA256
```

Kaynaktan derlemek ya da paketi kendin üretmek için: [installer/README.md](installer/README.md)

## Kullanım

Tepsi uygulaması:

```powershell
.\.venv\Scripts\ekran-gui.exe
```

- `Ctrl+Shift+R` ya da tepsi simgesine sol tık: tam ekran kaydını başlat / durdur
- `Ctrl+Shift+A` ya da tepside **Alan kaydet**: ekran kararır, kaydedilecek alanı fareyle seç
  (tıklamak o ekranın tamamını seçer, Esc iptal eder). Kayıttayken aynı kısayol durdurur.
- `Ctrl+Shift+E` ya da tepside **Pencere kaydet**: imlecin altındaki pencere aydınlanır; tıklanan
  pencere öne gelir ve alanı kaydedilir (boş yere tıklamak o ekranın tamamı). Pencere kayıt
  sırasında taşınırsa alan yerinde kalır.
- Kayıt sürerken ekranın üstünde süre ve **Durdur** düğmesi olan bir çubuk durur
  (sürüklenebilir, videoya girmez). **Duraklat** düğmesi (ya da tepside *Kaydı duraklat*) kaydı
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
  Komut satırı: `ekran trim DOSYA --start 2 --end 1:30` ya da `--cut-end 3` (sondan 3 sn).
  **Bulanıklaştır**: videonun bir karesi üzerinde gizlenecek alanları sürükleyerek seç
  (Bulanık / Pikselli / Siyah kutu); kutular videonun tamamına uygulanır ve `<ad>_gizli.mp4`
  yazılır. İstersen orijinal Geri Dönüşüm Kutusu'na taşınır. Bulanık etki çok küçük yazılarda
  tahmin edilebilir kalabilir; kesin gizlilik için Siyah kutu önerilir.
- **Dosya adı**: varsayılan `ekran_2026-12-14_10-30-05.mp4`. Ayarlar → Kayıt yeri ve adı → **Dosya adı**
  kalıbıyla değiştirilebilir: `{tarih}` 2026-12-14, `{saat}` 10-30-05, `{yil}`, `{ay}`, `{gun}`
  (ör. `toplanti_{tarih}`). Aynı ad varsa sonuna `_2`, `_3` eklenir. **Kayıt bitince ad sor** açıksa
  kart ad kutusu hazır açılır. Komut satırında: `ekran record -o "C:\Videolar\demo.mp4"`.
- **Geri sayım** (Ayarlar → Geri sayım: 3 / 5 / 10 sn; varsayılan kapalı): kayıt başlamadan önce kaydedilecek
  alanın ortasında 3-2-1 çıkar; videoya girmez. Sayaca tıklamak ya da kısayola yeniden basmak iptal eder.
- Tepside **Ayarlar…**: kayıt klasörü ve dosya adı, kalite (Düşük/Orta/Yüksek), kare hızı (Otomatik/15/30/60), geri sayım,
  kısayollar, ses, kayıtta tuş/tıklama ve fare imleci gösterimi, **Windows açılınca başlat**;
  **Paylaşım** sekmesinde webhook, MinIO / S3 ya da SFTP.
- **Tuş ve tıklama gösterimi** (Ayarlar → Kayıtta göster; varsayılan kapalı): basılan kısayol kayıt
  alanının alt ortasında belirir (aynı tuş tekrarlanınca "×2"), tıklanan yerde halka çıkar (sol mavi,
  sağ turuncu). İkisi de videoya girer. "Yalnız kısayollar" kipi Ctrl/Alt/Win birleşimlerini ve
  Enter, Esc, F tuşları, oklar gibi özel tuşları gösterir; düz yazılan harfler ve AltGr karakterleri
  (ör. `@`) gösterilmez, böylece parolalar videoya girmez. "Tüm tuşlar" her şeyi gösterir.
- Tepside **Hakkında**: sürüm, lisans, kaynak kod bağlantısı ve diğer projelerimiz.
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

Belirteç `ayarlar.json` dosyasında düz metin saklanır.

Komut satırı (kurulu pakette `ekran-cli.exe`):

```powershell
.\.venv\Scripts\ekran.exe record --duration 10
```

Ses: `--audio none|mic|system|both` (varsayılan `system`: sistem sesi açık, mikrofon kapalı).
Mikrofonu adıyla seçmek için `--mic "AD"`; aygıt listesi `ekran doctor` çıktısında.

GIF: `ekran gif DOSYA [--fps 10] [--width 960] [-o çıktı.gif]`.

Paylaşma: `record ... --share` ya da var olan bir dosya için `ekran share DOSYA`
(hedef ayarlardan; `--url` verilirse o webhook'a, `--token` ile).

```powershell
.\.venv\Scripts\ekran.exe doctor
```

## Hedeflenen özellikler

- Sistem tepsisi simgesi, `Ctrl+Shift+R` ile başlat/durdur
- Tam ekran / pencere / alan seçerek kayıt
- Kayıtlar `Videolar\ekran` klasörüne; bitince bildirim (Klasörü aç / Kopyala / GIF yap)
- Komut satırı: `ekran record ...`
- İsteğe bağlı paylaşım: webhook (n8n) ile videonun kendisini gönderme
- Kurulum: sihirbazlı `setup.exe` (Python ve FFmpeg gömülü) + portable zip

## Geliştirme ortamı

Gerekenler: Python 3.12, FFmpeg (PATH'te ya da `EKRAN_FFMPEG` ile).

```powershell
winget install --id Python.Python.3.12 -e --scope user
winget install --id Gyan.FFmpeg -e
```

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

```powershell
.\.venv\Scripts\ekran.exe doctor
```

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## Yol haritası

1. Kayıt motoru + basit arayüz
2. `setup.exe` ve portable zip
3. Webhook (n8n) ✓
4. Ekstralar: MinIO/SFTP ✓, GIF ✓, bulanıklaştırma kutuları ✓, tuş gösterimi ✓

Ayrıntılı yapılacaklar ve test notları: [TODO.md](TODO.md)

## Lisans

MIT (bkz. [LICENSE](LICENSE)).

Paketle birlikte gelen FFmpeg ayrı bir projedir ve GPL v3 lisansıyla dağıtılır; ekran onu ayrı
bir süreç olarak çalıştırır. Qt/PySide6 LGPL v3 lisanslıdır. Üçüncü taraf bileşenlerin lisans
metinleri kurulum klasöründeki `licenses\` altında ve
[installer/licenses/THIRD_PARTY.txt](installer/licenses/THIRD_PARTY.txt) dosyasında.

## Diğer projelerimiz

**Süleyman Elbir · Veilo** — [veilo.tr](https://veilo.tr/) · [github.com/suleymanelbir](https://github.com/suleymanelbir)

_Söylediğiniz kurumda kalır_

### Belediye çözümleri

- **[Cepte](https://kentnabzi.veilo.tr/mobil-uygulamalar/#sehir)**: Belediye hizmetlerini tek mobil uygulamada toplayan altyapı.
- **[KentNabzı](https://kentnabzi.veilo.tr/)**: Uydu verisiyle kentsel büyümeyi izleyen, belediye müdürlükleri için web aracı.

### Kurumsal güvenlik

- **[Veilo Messenger](https://veilo.tr/)**: Kendi sunucunuzda çalışan şifreli kurumsal mesajlaşma ve arama.
- **[Voltbox](https://volt.veilo.tr/)**: Kurumsal şifre kasası.
- **[Gateway](https://gateway.veilo.tr/)**: Kurum içi çok faktörlü kimlik doğrulama (MFA) sunucusu.
- **[Axon](https://axon.veilo.tr/)**: Cihaz ve sunucu yönetimi.
- **[Radar](https://radar.veilo.tr/)**: Saldırı tespiti ve tepki.

### Ücretsiz uygulamalar

- **[Veilo Authenticator](https://auth.veilo.tr/)**: İnternet izni olmayan, çevrimdışı 2FA uygulaması.
- **[Mümin Kur'an](https://play.google.com/store/apps/details?id=com.selbir.hafizapp)**: Android uygulaması (Google Play).
- **[Tecvid Okulu](https://play.google.com/store/apps/details?id=com.selbir.tecvidokulu)**: Android uygulaması (Google Play).
