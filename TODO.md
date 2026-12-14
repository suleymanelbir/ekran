# Yapılacaklar

## Bekleyen

- [x] **"Diğer projelerimiz"**: içerik `src/ekran/data/projects.json`'da (internetten çekilmez).
  Hakkında penceresi, kurucunun son sayfası (tek satır + tek bağlantı) ve README bu dosyadan beslenir.
- [x] **Kurulum (2. adım)**: `installer/build.ps1` → PyInstaller klasörü + portable zip + Inno Setup `setup.exe`.
  Yönetici izni yok (`%LOCALAPPDATA%\Programs\ekran`), Başlat menüsü kısayolu, isteğe bağlı masaüstü
  kısayolu ve "Windows açılınca başlat". FFmpeg ve lisans bildirimleri (`licenses\`) pakette.
- [x] **GitHub deposu**: https://github.com/suleymanelbir/ekran (herkese açık), `projects.json` ile aynı.
- [x] **Webhook (n8n) paylaşımı (3. adım)**: Ayarlar → Paylaşım sekmesi (adres, belirteç, otomatik gönder,
  bağlantı denemesi). Video multipart/form-data `data` alanında, akışla (belleğe almadan) gönderiliyor;
  yanıttaki `url`/`link` bildirimde kopyalanabiliyor. Bildirimde Gönder / ilerleme / Tekrar dene.
  CLI: `ekran share DOSYA`, `ekran record --share`.
- [x] **MinIO / S3 ve SFTP**: Paylaşım sekmesinde hedef seçimi. S3: bağımlılıksız SigV4, akışla tek PUT,
  imzalı 7 günlük bağlantı ya da genel adres; "dene" kovaya HEAD atar. SFTP: Windows OpenSSH `scp.exe`,
  yalnız anahtar; "dene" sftp ile giriş + `cd`.
- [ ] **Gerçek bir MinIO'ya yükle** (imza AWS test vektörleri ve bağımsız doğrulayıcılı sahte sunucuyla sınandı).
- [ ] S3'te 5 GB üstü dosyalar için çok parçalı (multipart) yükleme
- [ ] SFTP'de yükleme ilerlemesi (scp -q ilerleme vermiyor; şu an %0 → %100)
- [ ] **Webhook'u gerçek bir n8n kurulumuyla dene** (şu an yerel test sunucusuyla doğrulandı).
- [x] Webhook belirteci ve S3 gizli anahtarı diskte **DPAPI ile şifreli** (`dpapi:` önekli; kullanıcı hesabına bağlı,
  başka hesap/bilgisayarda çözülemez → boş gelir, yeniden girilir). Eski düz metin değerler okunur, sonraki kayıtta şifrelenir.
- [x] **Ağır yükte sesli kayıt tamamen kayboluyor** (çözüldü, 0.7.0): işlemci %100 iken WASAPI loopback saniyede
  48000 yerine ~1000 örnek verebiliyor, aygıtı açmak da saniyeler sürüyor; FFmpeg ses paketi alamayınca dosya
  yazmıyordu. Artık ses duvar saatine bağlı (`audio.Pacer`): FFmpeg kanala bağlandığı andan itibaren geride
  kalan süre sessizlikle doldurulur, ileri kaçan birikmiş ses atılır. %100 yükte 6/6 + 6/6 deneme dosya ve
  sesle yazıldı (önce 2/4 kayıp). FFmpeg hata özeti artık kodlayıcı istatistiği değil hata satırlarını gösterir.
- [ ] Komut satırında `--duration` ile sesli kayıt %100 yükte ~2 sn uzun çıkıyor (FFmpeg `q`'yu geç işliyor).
  Süre artık görüntü girişi açılınca sayılıyor (önce başlatma anından sayılıyor, kayıt 1 sn'ye düşebiliyordu).
- [ ] **Paket boyutu**: setup.exe 93 MB, zip 135 MB; çoğu FFmpeg "full" derlemesi (231 MB). Yalnız gereken
  kodlayıcı/filtrelerle (ddagrab, gdigrab, dshow, libx264, nvenc/qsv/amf, aac, amix) özel ya da "essentials"
  derlemesi boyutu ciddi küçültür.
- [ ] **Kod imzalama**: imzasız setup.exe'de SmartScreen uyarısı çıkar (README'de açıklandı).
- [x] **0.1.0 yayını**: GitHub Release'te setup.exe, portable zip ve SHA-256 özetleri.
- [x] **Yakalama yöntemi seçimi**: ddagrab, açılmazsa gdigrab (uyarıyla). Kodlayıcı: NVENC → QSV → AMF → libx264.
- [x] **ddagrab monitörün bağlı olduğu karta yönlendiriliyor** (DXGI ile monitör → kart/çıkış eşlemesi,
  `-init_hw_device d3d11va=…:N -filter_hw_device … -filter_complex ddagrab=…`).
- [x] **gdigrab'a düşünce 15 fps + libx264 ultrafast** (`--fps` ile değiştirilebilir).
- [ ] **ddagrab + donanım kodlayıcı yolunu modern bir makinede dene.** Bu makinede donanım kodlayıcı yok;
  ddagrab yalnız Intel'e bağlı ikinci monitörde (libx264 ile) çalıştırılabildi.
- [ ] **ddagrab + libx264 zayıf işlemcide gdigrab'dan yavaş kalabiliyor** (aşağıdaki ölçüme bakın).
  Donanım kodlayıcı yoksa ve işlemci zayıfsa gdigrab'ı tercih etmek ya da ddagrab'da da fps düşürmek düşünülebilir;
  önce modern bir makinede ölçülmeli.
- [x] **"Tam ekran" = birincil monitör.** Tüm masaüstü (birden çok monitör) seçeneği ileride eklenebilir.
- [ ] Sıfır kopya yol: ddagrab karelerini `hwdownload` yerine doğrudan donanım kodlayıcıya ver
  (şu an kareler önce belleğe indiriliyor; çalışır ama işlemciye biraz yük bindirir).
- [x] **Ses**: `--audio none|mic|system|both`, varsayılan sistem sesi. Mikrofon FFmpeg dshow;
  sistem sesi WASAPI loopback (PyAudioWPatch) → adlandırılmış kanal → FFmpeg. Tüm girişler duvar
  saatiyle zamanlanıp ortak sıfıra kaydırılıyor. Tepsi menüsünde Ses alt menüsü, çubukta mikrofon etiketi.
- [ ] **Mikrofon yolunu gerçek bir mikrofonla dene** (bu makinede kayıt aygıtı yok; yalnız birim testleri var).
  `both` (amix) da mikrofonsuz denenemedi.
- [x] **Mikrofon seviye göstergesi ve sessize alma**: FFmpeg mikrofon zincirinde `astats` (RMS dBFS) →
  motor günlükten okur, çubuktaki etikette canlı gösterge; etikete tıklamak kayıt sürerken
  `volume@mic`'i 0/1 yapar (FFmpeg 'c' komutu). Seviye satırları günlüğe yığılmaz.
- [x] **Kayıt sırasında varsayılan hoparlör değişirse** (kulaklık takıldı/çıkarıldı) sistem sesi yeni aygıta
  geçiyor: Core Audio'dan (IMMDeviceEnumerator) saniyede bir varsayılan aygıt kimliği okunuyor; değişince
  loopback yeniden açılıyor, biçim farklıysa (Hz / kanal) FFmpeg'e söylenen biçime çevriliyor.
- [ ] Hoparlör değişimini gerçek bir kulaklıkla dene (yalnız zorlanmış değişimle sınandı).

### Arayüz

- [x] Tepsi simgesi (boşta / kayıtta), sağ tık menüsü, sol tıkla başlat/durdur
- [x] Ctrl+Shift+R genel kısayolu (RegisterHotKey); kullanımdaysa uyarı
- [x] Kayıt çubuğu: süre + Durdur, sürüklenebilir, kayıttan hariç (SetWindowDisplayAffinity)
- [x] Bitti bildirimi: Klasörü aç / Kopyala / dosya adına tıkla → aç
- [ ] **Kısayolu gerçek klavyeyle dene** (yönetici olarak açık bir pencere öndeyken de).
  Otomatik testte sahte tuş basışları UIPI yüzünden yönetici VS Code'a takıldı; uygulama içi yol
  WM_HOTKEY göndererek doğrulandı.
- [x] Bildirimde **GIF yap** (tek geçiş palettegen/paletteuse, 10 fps, ≤960 px; ilerleme bildirimde).
  CLI: `ekran gif`. Bitince "GIF'i kopyala" / "klasörde göster".
- [x] **Bulanıklaştırma kutuları** (kayıt sonrası): bildirimde "Bulanıklaştır" → kare üzerinde kutu çiz/taşı/sil,
  zaman çubuğuyla kare seç, Bulanık / Pikselli / Siyah kutu; `<ad>_gizli.mp4`, ses kopyalanır,
  orijinal isteğe bağlı Geri Dönüşüm Kutusu'na. Sonuçta yeni bitti bildirimi (GIF/Gönder oradan).
- [x] Bulanıklaştırmada kutuya zaman aralığı (yalnız şu saniyeler arası) ve kutu boyutlandırma tutamakları (0.6.0)
- [ ] Kayıt sırasında canlı gizleme (orijinal hiç diske yazılmadan); şu an yalnız kayıt sonrası
- [x] GIF ayarları (5/10/15/20 kare/sn, 480/640/960/1280 px) ve 300 kareden uzun GIF'te uyarı (yine de yap / önce kırp)
- [x] **Alan seçici**: ekran kararır, sürükleyerek dikdörtgen (tıkla: tüm ekran, Esc/sağ tık: iptal).
  Tepside "Alan kaydet" + Ctrl+Shift+A; kayıtta alanın dışında kırmızı çerçeve.
- [x] **Tuş ve tıklama gösterimi**: WH_KEYBOARD_LL / WH_MOUSE_LL kancaları (yalnız kayıt sürerken),
  alt ortada kısayol etiketi, tıklama halkası; ikisi de videoya giriyor. Varsayılan kapalı;
  "yalnız kısayollar" kipi düz yazıyı ve AltGr karakterlerini göstermez.
- [ ] Tuş gösterimini yönetici olarak çalışan bir pencere öndeyken dene (UIPI: düşük düzey kancalar
  yüksek bütünlüklü pencerelerin girişini görür mü?)
- [x] **Pencere seçici**: Ctrl+Shift+E / tepside "Pencere kaydet". Görünür pencereler Z sırasıyla
  (DWM gerçek sınırı, gizli/araç/kabuk pencereleri hariç), üzerine gelince vurgu + başlık + boyut;
  tıklanan pencere öne gelir, merkezinin olduğu monitörle kırpılıp alan olarak kaydedilir.
- [ ] Pencere taşınınca kaydın onu izlemesi (Windows Graphics Capture / gfxcapture ile pencere yakalama)
- [x] **Ara sıra kilitlenme / çökme giderildi**: Python'un otomatik çöp toplayıcısı arka plan iş parçacığında
  (paylaşım, GIF, ses…) döngüsel bir Qt nesnesini silince `~QObject` Qt kilidini tutup GIL'i bekliyor,
  ana iş parçacığı da tersini yapıyordu (py-spy ile yerel yığından görüldü). Artık otomatik GC kapalı;
  `ui/gcguard.py` eşikleri 0,5 sn'de bir ana iş parçacığında denetleyip topluyor. Testlerde de aynısı;
  takılan test 60 sn sonra yığın dökümünü `%TEMP%\ekran-test-takilma.log`'a yazıyor.
- [x] **Ayarlar penceresi**: kayıt klasörü, kalite (Düşük/Orta/Yüksek = CRF 30/23/18), iki kısayol, ses.
  `%APPDATA%\ekran\ayarlar.json` dosyasına yazılıyor.
- [ ] Alan seçiminde farklı ölçekli (DPI) monitörü gerçek makinede dene (bu makinede iki ekran da %100)
- [x] Hakkında penceresi: sürüm, MIT, lisans metinleri klasörü, GitHub, "Diğer projelerimiz" (üç grup)
- [x] Tek kopya: kullanıcıya özel QLocalServer kanalı; ikinci açılış çalışan kopyaya "show" gönderip çıkar,
  çalışan kopya açık penceresini öne getirir ya da "zaten açık" bildirimi gösterir
- [x] Başlangıçta otomatik açılma: kurucuda seçenek (HKCU\...\Run), kaldırınca silinir
- [x] Ayarlarda **"Windows açılınca başlat"** (kurucuyla aynı `HKCU\...\Run` değeri; geliştirme ortamında kapalı),
  **kare hızı** (Otomatik / 15 / 30 / 60) ve **fare imlecini göster** seçenekleri.

## Test notları

### 2026-12-14 — 0.6.0: kamera, ekrana çizim, bulanıklaştırmada zaman aralığı, rehber

- **Canlı uçtan uca deneme** (gerçek tepsi uygulaması, gerçek kancalar, gdigrab, kendi test penceresinin
  alanı): iki gönderilmiş tıklama rehberde tam yerinde (fark 0,000), adım 1'de kırmızı işaret; çizilen
  sarı ok ve köşedeki kamera balonu (sahte lavfi kamera) videoda. İlk denemede balon videoda yoktu:
  gösterilirken öne alınmıyordu, düzeltildi. Kayıtlar silindi.
- **Kamera:** FFmpeg dshow → 320x320 RGB ham kare → yuvarlak balon (kayıttan dışlanmaz). Bu makinede kamera
  yok: gerçek kamerayla denenmedi.
- **Çizim:** tuval kaydedilen alanın üstünde (videoya girer), araç çubuğu dışlanır. Çizim kipinde neredeyse
  saydam örtü (tamamen saydam piksel tıklamayı geçirir); kipten çıkınca `WindowTransparentForInput`.
- **Bulanıklaştırma:** `Box.start/end` → `enable='between(t,…)'` (overlay ve drawbox). Tutamaçlarla
  boyutlandırma; etkin olmayan kutu soluk.
- [ ] Gerçek bir kamerayla dene (dshow adı, ilk karenin gelme süresi, kamera başka uygulamadaysa hata metni)
- [ ] Çizim tuvali çoklu monitörde, farklı DPI'da dene
- [ ] Kamera balonu ve çizim yalnız masaüstü yakalamada videoya girer (pencere kaydı da alan olarak
  yakalandığı için şu an hepsi masaüstü); ileride pencere başlığıyla yakalama eklenirse görünmez

### 2026-12-14 — Rehber prototipi (tıklamalardan adım adım rehber)

- **Kayıt:** Ayarlar → Genel → *Rehber için adımları kaydet*. Mevcut tuş/tıklama kancaları gösterim kapalıyken
  de kurulur; olaylar `steps.StepLog`'a, zaman `ctrl.elapsed`'ten (duraklatılan aralık hariç; duraklatılmışken
  olay atılır). Konum yakalanan alana göre 0–1 (alan, pencere ya da monitör). Yalnız kısayollar ve
  Enter/Esc/Tab/Del/F tuşları; düz yazı (parolalar) dosyaya girmez. Bitişte `<ad>.steps.json`; yeniden
  adlandırınca yan dosya da taşınır.
- **Rehber:** `guide.build_guide` → `<ad>_rehber/` (`index.html`, `rehber.md`, `adim-NN.jpg`). Çift tıklamalar
  ve art arda aynı tuş birleşir; tıklanan yere beyaz+kırmızı kare işaret. Kayıt kartında **Rehber**, CLI'da
  `ekran guide`. Sentetik videoyla üretilen örnek tarayıcıda açılıp bakıldı.
- [x] Gerçek bir kayıtla (canlı kancalar) uçtan uca dene: kullanıcı 0.6.0 kurulumunda sessiz ve sistem sesli
  kayıtla denedi (2026-12-14), işaretler doğru yerde ve doğru anda; sesli kayıttaki kayma karede fark edilmiyor
- [ ] Pencere kaydında pencere taşınırsa konumlar kayar (başlangıçtaki dikdörtgen kullanılıyor)
- [ ] Sonraki adımlar: sesi yazıya çevirip adım açıklamasına ekleme, tıklanan düğmenin adını
  (UI Automation) yazma, adımları düzenleme/silme ekranı

### 2026-12-14 — 0.5.0: İngilizce arayüz, güncelleme bildirimi, winget

- **Dil:** `i18n.t(tr, en)`; metin ve karşılığı yan yana. Dil sırası: `EKRAN_LANG` → `ayarlar.json` `language`
  → Windows arayüz dili. Testler `EKRAN_LANG=tr` ile (conftest). İngilizce görünüm: ayarlar, kayıt kartı,
  kayıt çubuğu ve Hakkında ekran dışında görüntüye alınıp bakıldı; taşma yok. CLI `--help` İngilizce.
  `projects.json`'da `_en` alanları; README bölümü ve kurucu metni `load_projects(lang="tr")` ile Türkçe kalır.
- **Kurucu:** `english` + `turkish`, dil sorulmaz (Windows dili; Türkçe değilse İngilizce). `AppPublisher` eklendi.
- **Güncelleme:** `update.py`; açılıştan 30 sn sonra ve saatte bir "24 saat geçti mi" bakılır. Canlı GitHub
  API'den 0.4.0 doğru okundu. Testler ağa çıkmaz (conftest `fetch_latest`'i engeller).
- **winget:** `packaging/winget/` manifestleri `winget validate` ile geçti; winget-pkgs'e gönderilmedi.
- [ ] winget-pkgs'e pull request (kullanıcının GitHub hesabıyla)
- [ ] Kurucuyu İngilizce Windows'ta dene (bu makine Türkçe)

### 2026-12-14 — GitHub Actions

- [x] Her push'ta Windows'ta ruff + pytest (`.github/workflows/ci.yml`).
- [ ] Araştır: tam tur tek süreçte çalışınca GitHub'ın Windows Server ortamında `test_trim_dialog_saves`
  başında süreç çöküyor ("Fatal Python error: Aborted", bir kez "access violation"). Yerelde 284 test
  defalarca temiz; testin kendisi, `test_trim.py` ve yeni dosyalarla ikili denemeler CI'de de geçiyor.
  Önceki testlerden kalan bir durum (zamanlayıcı, tepsi balonu, yerel kanca?) olabilir. Şimdilik CI her
  dosyayı ayrı süreçte çalıştırıyor.

### 2026-12-14 — Ekran görüntüsü ve duraklatma kısayolu

- [x] `Ctrl+Shift+4` (macOS'taki Cmd+Shift+4 gibi): alan seç → PNG kayıt klasörüne (ad kalıbıyla) ve panoya;
  bildirime tıklamak dosyayı klasörde gösterir. FFmpeg gdigrab tek kare, imleç yok. `-framerate 1` gdigrab'ı
  ~7 sn bekletiyordu; 30 ile 0,2–0,8 sn. Komut satırı: `ekran shot [--monitor N | --region | --all] [-o]`.
- [x] `Ctrl+Shift+F9`: kaydı duraklat / sürdür (Ctrl+Shift+P VS Code'da komut paleti olduğu için seçilmedi).
- [x] Testler yük altında: işlemci %100'deyken zamana duyarlı testlerin bekleme süreleri uzatıldı.

### 2026-12-14 — GIF ayarları

- [x] Ayarlarda GIF kare hızı ve genişliği; kartta uzun videoda uyarı. Ayarlar penceresi 947 px'e çıkınca
  Genel sekmesi kaydırılabilir yapıldı (küçük ekranlara sığsın), koyu kaydırma çubuğu.

### 2026-12-14 — Geri sayım

- [x] Ayarlarda **Geri sayım** (Yok / 3 / 5 / 10 sn). Tam ekran, alan ve pencere kaydında alanın ortasında
  sayaç; tıklamak ya da aynı kısayol iptal eder. Gerçek ekranda: 3 sn sayım, kayıt 3,8 sn sonra başladı,
  ilk karelerde sayaç yok.

### 2026-12-14 — Duraklat / sürdür

- [x] Çubukta ve tepside **Duraklat / Sürdür**. Her duraklatmada parça kapanır, sürdürünce aynı ayarlarla
  yeni parça başlar, durdurunca `concat -c copy` ile birleşir; parça dosyaları silinir.
- MP4 yazıcısı video zaman tabanını kayıttan kayda farklı seçiyordu (1/15000, 1/15360): kayıpsız birleştirmede
  görüntü 9,5 sn / ses 7,3 sn çıktı. Kayıt komutuna `-video_track_timescale 90000` eklendi; sonra 3 parçalı
  sesli kayıt: görüntü 7,20 sn, ses 7,23 sn, uyarı yok.
- ~~Her parçanın sonunda ~0,3 sn fazladan görüntü~~ **Düzeltildi (2026-12-14):** sesli kayıtta zaman damgaları
  kayıt başına (`_base`) göre; `stop()` istek anını `cut_at` olarak saklar, birleştirme concat listesinde
  `outpoint` ile parçayı o saniyede bitirir (yeniden kodlama yok). Ölçüm (gdigrab, 3 sn): sessiz kayıtta fark
  −0,1…+0,06 sn (kesmeye gerek yok); sesli kayıtta video basış anından 0,1–0,4 sn uzun ('q' işlenene kadar yakalama sürüyor).
- [x] Duraklat için genel kısayol: `Ctrl+Shift+F9` (Ayarlar'dan değiştirilebilir)

### 2026-12-14 — Kırpma

- [x] Kartta **Kırp**: iki tutamaçlı zaman çubuğu, sürüklenen tutamacın karesi önizlenir; `ekran trim`.
  Yeniden kodlanır (girişte -ss/-to): kırpılmış videonun ilk karesi kaynaktaki 1,500. sn karesiyle aynı (45. kare).
- [ ] Hızlı kayıpsız kırpma seçeneği (-c copy; yalnız anahtar karelerden keser)

### 2026-12-14 — Dosya adı ve yeniden adlandırma

- [x] Kartta **Yeniden adlandır** (F2), ayarlarda **dosya adı kalıbı** ({tarih} {saat} {yil} {ay} {gun}) ve
  **Kayıt bitince ad sor**. `ekran record` artık `-o` yoksa ayarlardaki klasörü ve kalıbı kullanıyor.
- Windows'ta `Path` karşılaştırması harf büyüklüğüne duyarsız: yalnız büyük/küçük harf değişikliği
  (`demo` → `Demo`) ilk yazımda sessizce atlanıyordu; testte yakalandı, ad metniyle karşılaştırılıyor.
- Gerçek kayıt: ayarlarda `deneme_{saat}` → `kayitlar\deneme_11-18-22.mp4`.

### 2026-12-14 — Kilitlenme avı ve 0.2.0 derlemesi

- Düzeltmeden önce tam test turlarının çoğu S3/webhook testlerinde asılıyordu (5 turun 4'ü); düzeltmeden
  sonra 6 tur üst üste temiz (190 test, ~30 sn).
- `installer\build.ps1` ile `ekran-0.2.0-setup.exe` ve `ekran-0.2.0-portable.zip`; paketteki ekran-cli ile
  3 sn sesli kayıt ve GIF denendi, yeni modüllerin pakette olduğu doğrulandı.

### 2026-12-14 — Mikrofon seviyesi ve sessize alma

- Makinede mikrofon olmadığı için aynı filtre zinciri sinüs girişiyle sınandı: seviye ≈ -21 dBFS okundu
  (saniyede ~47 ölçüm), kayıt sürerken sessize alma komutundan sonra ses 2,03. sn'den itibaren sessiz.
  Recorder'ın stdin/stderr tesisatı da gerçek FFmpeg süreciyle test edildi.

### 2026-12-14 — Hoparlör değişimi

- Gözcüye kaydın 2. saniyesinde farklı aygıt kimliği döndürtüldü: 5 sn'lik sesli kayıtta 1 geçiş, hata yok,
  ses 5,25 sn / görüntü 5,27 sn (kesinti yok). Normal sesli kayıt (değişimsiz) da yeniden denendi.
- Dönüştürücü: 44,1 kHz mono → 48 kHz stereo 1000 parçada ±2 örnek; 5.1 → stereo; doğrusal ara değer.

### 2026-12-14 — MinIO / S3 ve SFTP

- S3 imzası: AWS belgelerindeki presign örneği (imza `aeeed9bb…`) ve imza anahtarı örneği (`f4780e2d…`) birebir.
  Sahte S3 sunucusu imzayı ekran'dan bağımsız yazılmış doğrulayıcıyla denetledi; boşluklu ve Türkçe
  karakterli dosya adı, yanlış gizli anahtar (→ ipucu), olmayan kova (→ ipucu), HEAD denemesi.
- SFTP: bu makinedeki OpenSSH `sshd.exe` ile 127.0.0.1:2299'da geçici sunucu (yalnız anahtar) açıldı;
  "Bağlantıyı dene" (giriş + cd) ve adında boşluk olan 500 KB dosyanın yüklenmesi başarılı, dosya bayt bayt aynı.
  Sunucu sonra kapatıldı, known_hosts'taki deneme kaydı silindi.

### 2026-12-14 — Tuş ve tıklama gösterimi

- Gerçek kancalar bu makinede kuruldu (2 kanca); keybd_event ile Ctrl+F24 → "Ctrl + F24" etiketi, düz "A" gösterilmedi.
- 800×380 alan kaydı (gdigrab) sırasında etiket ve iki tıklama halkası: üçü de videoda görünüyor
  (gdigrab yarı saydam pencereleri yakalıyor). İlk denemede halka küçük ve hızlı solduğu için zor seçiliyordu;
  84 px, 650 ms, koyu konturla büyütüldü, 15 fps kayıtta ~6 karede net görünüyor.
- Birim testleri: 18 tuş/kip durumu (AltGr ve Shift+harf gizli), Türkçe düzende Ğ/Ş, tekrar sayacı, ayarlar.

### 2026-12-14 — Bulanıklaştırma

- Test deseninde (1280×720, sesli) üç etki: kutu içi ortalama renk farkı > 25, kutu dışı < 8 (piksel örneklemesi);
  ses akışı kopyalandı; videonun kenarına taşan kutu kırpıldı, kenarlar çift sayıya hizalandı.
- Düzenleyici gerçek fare olaylarıyla: çiz, taşı, Delete ile sil, çok küçük kutuyu reddet, kaydet → `_gizli.mp4`.
- Bulunan hata: kutu çift sayıya hizalanırken genişlik hizalamadan önce hesaplanıyordu (2 px eksik); düzeltildi.

### 2026-12-14 — GIF

- 4 sn'lik gerçek ekran kaydı (1920×1080, 925 KB) → 960×540 GIF, 0,75 MB; kare kontrol edildi:
  yazılar okunuyor, renk bantlaşması yok.
- Birim testleri: boyut (büyütmeme), ilerleme, aynı adlı GIF'in üstüne yazmama, bozuk dosyada hata,
  bildirimde GIF düğmesinden uçtan uca.

### 2026-12-14 — Webhook paylaşımı

- `ekran record --duration 3 --audio none --share --url http://127.0.0.1:8765/webhook/ekran`: yerel test
  sunucusu multipart gövdeyi ayrıştırdı; `data` 423 014 bayt (dosyayla aynı), `duration` 3.00, `created_at`
  saat dilimiyle. Alınan dosya ffprobe'da 3,00 sn. Yanıttaki `url` CLI çıktısına yansıdı.
- Birim testleri: alanlar, Authorization, chunked kullanılmaması, ilerleme, 404/403 ipuçları, bağlantı hatası,
  ayarlar penceresindeki doğrulama ve "Bağlantıyı dene", bildirim durumları, tepside otomatik gönderim.
- Ayarlar (Genel / Paylaşım sekmeleri) ve bildirim (gönderiliyor %42 / gönderildi + bağlantı) ekran görüntüleriyle kontrol edildi.

### 2026-12-13 — setup.exe kurulum testi (0.1.0.dev0)

- Sessiz kurulum (`/VERYSILENT /TASKS="autostart"`): yönetici modu yok, `%LOCALAPPDATA%\Programs\ekran`'a kurdu;
  Başlat menüsü kısayolu, HKCU Run değeri, Uygulamalar listesinde sürüm ve `licenses\` (7 dosya) tamam.
- Kurulu `ekran.exe` açıldı; ikinci açılış 1 sn içinde çıktı, çalışan kopya isteği aldı, tek süreç kaldı.
- Kurulu `ekran-cli.exe record --duration 4`: gömülü FFmpeg ile 1920×1080 H.264 + AAC, 4,9 sn.
- Arayüzle yeniden kurulum: çalışan ekran'ı algılayıp Restart Manager ile düzgün kapattı (günlükte "kapandı (0)"),
  önceki görev seçimlerini hatırladı, "Bitti"den sonra yeniden başlattı.
- Bulunan hata: son sayfadaki metin/bağlantı RunList'in altında kalıp görünmüyordu; RunList kısaltılarak düzeltildi.

### 2026-12-13 — 5 saniyelik tam ekran kaydı (`ekran record --duration 5`)

Makine: Intel Core i3-4170, ATI Radeon HD 3450 (1920×1080, birincil) + Intel HD 4400 (1280×1024).

- **Dosya**: oluştu, `Videolar\ekran\ekran_2026-12-13_20-19-44.mp4`, 174 KB, H.264, yuv420p.
- **Süre**: doğru. 4,97 sn, 149 kare, 30 fps sabit.
- **Netlik**: iyi. Karelerde metin (GitHub sayfası, uygulama yazıları) okunuyor; bozulma/blok yok.
- **Takılma: VAR.** 149 karenin 124'ü kopya kare. Gerçekte saniyede ~5 farklı kare yakalandı;
  hareketli içerik (fare, kaydırma) kesik kesik görünür.
  - Sebep ekran yakalama: gdigrab tüm masaüstünü (3200×1084) kodlamasız bile en fazla ~9,6 fps okuyor;
    libx264 eklenince ~5 fps'e düşüyor.
  - Yalnız birincil monitör (1920×1080) + `-preset ultrafast`: ~14 fps (yakalama tavanı ~16 fps).
  - ddagrab ve gfxcapture bu makinede açılmıyor (Direct3D 11 gerekli; HD 3450 desteklemiyor).
  - Intel Quick Sync (h264_qsv) donanım kodlayıcı da açılmadı.
  - Modern ekran kartlı makinelerde ddagrab ile 30/60 fps beklenir; bu makinede gdigrab ile ~15 fps tavan.

### 2026-12-13 — Otomatik yöntem/kodlayıcı seçiminden sonra 10 saniyelik kayıt

Ekranda saniyede 60 kez değişen sayaç + kayan kare gösteren bir test penceresi açıkken (`ekran record --duration 10`).

- **Seçim**: ddagrab açılmadı ("Cannot allocate memory") → gdigrab'a düşüldü, uyarı verildi.
  Donanım kodlayıcı yok → libx264 (ultrafast), uyarı verildi. Geri dönüş beklendiği gibi çalıştı.
- **Dosya**: 1920×1080 (yalnız birincil monitör), 10,00 sn, 300 kare, 30 fps sabit, 973 KB.
- **Gerçek fps: ~13-15. Hedef (25) tutmadı.** FFmpeg 300 karenin 170'ini kopyaladı (130 gerçek kare = 13 fps).
  Ardışık karelerde sayaç: 842, 848, 848, 852, 852, 856, 856, 860, 860, 865 — her görüntü ~2 kare sürüyor.
  (mpdecimate 22 fps saydı; kodlayıcının kopya karelerdeki küçük farkları yüzünden fazla sayıyor, güvenilmez.)
- **Netlik**: iyi. Sayaç rakamları keskin, fare imleci görünüyor, yırtılma/bozulma yok.
- **Önceki duruma göre**: 5 fps → 13-15 fps (tüm masaüstü yerine yalnız birincil monitör + ultrafast).

### 2026-12-13 — Teşhis: ddagrab ve QSV neden açılmıyor

- Yerel oturum (Uzak Masaüstü değil), sanal makine değil.
- **ddagrab, birincil monitör**: "Failed creating internal buffer texture". Monitör Radeon HD 3450'ye bağlı:
  sürücü 8.970.100.9001 (2015), **WDDM 1.1**, özellik düzeyi en fazla **10_1**. Desktop Duplication
  WDDM 1.2 + D3D11 ister; bu kart için Windows 10'da daha yeni sürücü yok.
- **ddagrab, ikinci monitör**: Intel HD 4400'de (WDDM 2.0, 11_1) çalışıyor, ama yalnızca karta yönlendirilince.
  `-f lavfi -i ddagrab` biçiminde `-filter_hw_device` yok sayılıyor ve ddagrab her zaman ilk karta (Radeon) gidiyor.
- **h264_qsv**: "Error creating a MFX session: -9" (MFX_ERR_UNSUPPORTED). FFmpeg 9.1 oneVPL ile oturum açıyor;
  Haswell (4. nesil) Intel ile açılmıyor. Eski Media SDK çalışma dosyası (libmfxhw64.dll 7.16) yüklü. Karar: libx264 kalsın.

### 2026-12-13 — Kart yönlendirmesi + gdigrab 15 fps sonrası ölçüm (10 sn, 60 Hz sayaçlı test penceresi)

| Kayıt | Yöntem | Ayar | Kare / kopya | Gerçek fps |
|---|---|---|---|---|
| Birincil (Radeon), varsayılan | gdigrab (geri dönüş) | 15 fps | 150 / 34 | ~11,6 |
| Birincil (Radeon) | gdigrab | 20 fps | 200 / 76 | ~12,4 |
| İkinci (Intel), varsayılan | ddagrab, kart 1 | 30 fps | 300 / 195 | ~10,5 |
| İkinci (Intel) | gdigrab | 30 fps | 299 / 154 | ~14,5 |

- **Birincil, 15 fps**: ardışık 12 karede hiç kopya yok; sayaç her karede 4-5 artıyor (ideal 4). Düzenli, akıcı.
  20 fps biraz daha fazla gerçek kare veriyor ama kopyalar %38'e çıkıyor, hareket düzensizleşiyor. 15 seçildi.
- **İkinci monitörde ddagrab**: kareler düzensiz (949, 957, 957, 962, 962, 963…). Kodlamasız ddagrab bu monitörde
  ~20 yeni kare/sn görüyor; yani ekranın kendisi ~20 fps güncelleniyor (test penceresi büyük olasılıkla Radeon'da
  çiziliyor ve kartlar arası kopyalanıyor). libx264 + hwdownload ile i3-4170'te ~10,5'e düşüyor.
- **Netlik**: tüm kayıtlarda iyi; rakamlar keskin.

### 2026-12-13 — Tepsi uygulaması denemesi

- Uygulama açıldı, ön yoklamalar arka planda; kısayoldan kayda geçiş ~0,25-0,5 sn.
- Durdurma ~1 sn; 50,4 sn'lik video, başlat-durdur arası gerçek süreyle tutuyor.
- Kayıt çubuğu ekranda (848,10, 223×54) ve `WDA_EXCLUDEFROMCAPTURE` ile hariç; videodan alınan
  karede görünmüyor. Not: yarı saydam (layered) pencerelerde bu çağrı bu makinede hata 8 veriyor;
  çubuk bu yüzden saydamlıksız, köşeler maskeyle yuvarlatılıyor.
- Bitti bildirimi sağ altta doğru konumda; süre ve boyut doğru.
- Sahte Ctrl+Shift+R basışları, ön plandaki pencere yönetici VS Code iken kayboldu (UIPI).
  Gerçek klavyeyle denenmeli.

### 2026-12-13 — Ses senkron testi (30 sn, sistem sesi)

Test penceresi her saniye ekranın ortasını 250 ms beyaz yakıp aynı anda 1 kHz bip çaldı. Videoda
parlamanın ilk göründüğü kare (signalstats) ile sesteki bip başlangıcı (silencedetect) karşılaştırıldı.

| Yol | Eşleşen | Ses − görüntü (ort.) | Sapma | İlk yarı / son yarı | Süre (görüntü / ses) |
|---|---|---|---|---|---|
| Birincil, gdigrab 15 fps | 29 | +93 ms | 73 ms | +95 / +92 ms | 30,47 / 30,56 sn |
| İkinci, ddagrab 30 fps | 29 | +59 ms | 61 ms | +60 / +58 ms | 30,20 / 30,16 sn |

- **Kayma yok**: 30 saniyede ilk ve son yarı arasındaki fark 2-3 ms.
- Ölçülen farkın çoğu test penceresinin kendi ses tamponu: bip'in yazılmasından loopback'te
  görünmesine kadar ayrıca ölçülen gecikme ortalama **92 ms** (PortAudio çıkış gecikmesi 96 ms).
  Bunu çıkarınca kaydedicinin kendi kayması gdigrab'da ~0 ms, ddagrab'da ~−33 ms (yaklaşık bir kare;
  ses birkaç on ms önde). Duyulamayacak düzeyde (dudak senkronu eşiği ~±45 ms içinde).
- Sapmanın büyük kısmı gerçek kare hızından: birincilde ~12, ikincide ~10 gerçek kare/sn (kare aralığı kadar belirsizlik).
- Mikrofon yolu denenemedi (makinede mikrofon yok).

### 2026-12-13 — Alan kaydı ve ayarlar penceresi

- Uygulamaya WM_HOTKEY (id 2 = Alan) gönderildi, gerçek fare olaylarıyla (400,300)→(1000,640) sürüklendi.
  Kayıt `Region(400, 300, 600, 340)` ile başladı; video **600×340**, 11,2 sn, sesli.
- Kırmızı çerçeve alanın dışında: ekran görüntüsünde var, video karesinde yok. Kayıt çubuğu kayıttan hariç.
- Karartma, seçim, boyut etiketi ve ayarlar penceresi ekran görüntüleriyle kontrol edildi.
- Bulunan hata: `QRect(nokta, nokta)` köşeleri dahil saydığı için alan 1 piksel geniş çıkıyordu; düzeltildi.
- Kısayolu gerçek klavyeyle deneme hâlâ bekliyor (bkz. yukarıdaki madde).