# Yapılacaklar

## Bekleyen

- [ ] **"Diğer projelerimiz" bölümü**: kurulumun (setup.exe) son sayfasına ve Hakkında penceresine eklenecek.
  Kurucu 2. adımda, Hakkında penceresi arayüzle birlikte gelecek.
- [x] **Yakalama yöntemi seçimi**: ddagrab, açılmazsa gdigrab (uyarıyla). Kodlayıcı: NVENC → QSV → AMF → libx264.
- [ ] **ddagrab + donanım kodlayıcı yolunu destekleyen bir makinede dene.** Bu makinede hiçbiri açılmıyor,
  yani o kod yolu henüz gerçek donanımda hiç çalıştırılmadı (yalnızca birim testleri var).
- [ ] **Eski donanımda 25 fps**: gdigrab bu makinede ~13-15 fps tavanında. Seçenekler: gfxcapture
  (Windows Graphics Capture) yoklaması, varsayılanı 1080p'den düşük ölçek/15 fps yapmak, ya da kabul etmek.
- [x] **"Tam ekran" = birincil monitör.** Tüm masaüstü (birden çok monitör) seçeneği ileride eklenebilir.
- [ ] Sıfır kopya yol: ddagrab karelerini `hwdownload` yerine doğrudan donanım kodlayıcıya ver
  (şu an kareler önce belleğe indiriliyor; çalışır ama işlemciye biraz yük bindirir).
- [ ] Ses: bu makinede dshow ses aygıtı görmüyor; sistem sesi için WASAPI loopback gerekecek.

## Test notları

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
