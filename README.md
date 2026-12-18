<div align="center">

# ekran

**Windows için hafif, açık kaynak ekran kaydedici.**<br>
Tek kısayolla kaydet → kırp, GIF yap, gizli alanları bulanıklaştır → kendi sunucuna gönder.

<a href="https://github.com/suleymanelbir/ekran/releases/latest/download/ekran-setup.exe"><img src="https://img.shields.io/badge/%E2%AC%87%20%C4%B0ndir%20(Windows)-ekran--setup.exe-2ea44f?style=for-the-badge&logo=windows&logoColor=white" alt="ekran'ı indir (Windows kurulum dosyası)" height="44"></a>

Her zaman en son sürüm · Windows 10/11, 64 bit · ücretsiz · [kurulumsuz (portable) zip](https://github.com/suleymanelbir/ekran/releases/latest/download/ekran-portable.zip) · [tüm sürümler](https://github.com/suleymanelbir/ekran/releases)

[![Sürüm](https://img.shields.io/github/v/release/suleymanelbir/ekran?label=s%C3%BCr%C3%BCm&color=4c8dff)](https://github.com/suleymanelbir/ekran/releases/latest)
[![Testler](https://github.com/suleymanelbir/ekran/actions/workflows/ci.yml/badge.svg)](https://github.com/suleymanelbir/ekran/actions/workflows/ci.yml)
[![Lisans: MIT](https://img.shields.io/badge/lisans-MIT-green)](LICENSE)
![Windows 10 | 11](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?logo=windows)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)

[**İndir**](https://github.com/suleymanelbir/ekran/releases/latest/download/ekran-setup.exe) · [Kullanım kılavuzu](docs/KULLANIM.md) · [Komut satırı](#komut-satırı-ve-otomasyon) · [Katkı](CONTRIBUTING.md) · [Code signing policy](#code-signing-policy) · [English](#english)

<img src="docs/img/hero.png" alt="ekran: üstte kayıt çubuğu, ortada kaydedilen alan, sağ altta kayıt bitti kartı" width="860">

</div>

## Neden ekran?

- **Tek kısayol, ayar gerektirmez.** `Ctrl+Shift+R` tam ekran, `Ctrl+Shift+A` alan, `Ctrl+Shift+E` pencere,
  `Ctrl+Shift+4` ekran görüntüsü. Hesap yok, filigran yok, süre sınırı yok.
- **Kayıttan sonrası da içinde.** Kırp, GIF yap, parola ya da API anahtarı gibi alanları bulanıklaştır,
  yeniden adlandır; başka programa geçmeden, kayıt bitti kartından.
- **Kendi sunucuna otomatik gönder.** n8n webhook, MinIO / S3 (AWS S3, Cloudflare R2, Backblaze B2) ya da SFTP.
  Bulut hesabı şart değil; videolar senin altyapında kalır.
- **Betiklenebilir.** `ekran-cli record --duration 60 --share`: zamanlanmış görevler, test otomasyonu,
  demo kayıtları.
- **Gizliliğe saygılı.** Telemetri yok. Ağa yalnız iki iş için çıkar: paylaşımı açarsan senin verdiğin adrese,
  bir de günde en fazla bir kez GitHub'a son sürümün numarasını sormak için (Ayarlar'dan kapatılabilir).
  Gizli anahtarlar diskte DPAPI ile şifreli. Tuş gösterimi düz yazılan harfleri göstermez, parolalar videoya girmez.
- **İşlemciyi yormaz.** Görüntü ekran kartından alınır (Desktop Duplication); NVIDIA NVENC, Intel Quick Sync
  ve AMD AMF kodlayıcıları kendiliğinden kullanılır, yoksa x264.
- **Türkçe ve İngilizce arayüz, MIT lisans.** Dil Windows'un diline göre seçilir; Ayarlar'dan değiştirilebilir.

## Özellikler

| | |
|---|---|
| **Kayıt** | Tam ekran, alan, pencere; çoklu monitör · sistem sesi, mikrofon ya da ikisi (canlı seviye göstergesi, kayıtta sessize alma) · köşede kamera görüntüsü · duraklat / sürdür · 3-2-1 geri sayım · kulaklık takılınca sistem sesi yeni aygıta geçer |
| **Ekran görüntüsü** | Alan seç → PNG kayıt klasörüne ve panoya (`Ctrl+Shift+4`) |
| **Düzenleme** | Kare doğruluğunda kırpma · GIF (kare hızı ve genişlik ayarlı) · bulanık / pikselli / siyah kutu ile gizleme (boyutlandırılabilir, istenirse yalnız belli saniyelerde) · yeniden adlandırma ve dosya adı kalıbı |
| **Rehber** | Kayıttaki tıklamalardan adım adım, ekran görüntülü rehber (HTML + Markdown): tıklanan düğmenin adı ("“Kaydet” düğmesine tıkla"), düzenleme ekranı (sil, sırala, açıkla), isteğe bağlı konuşmanın yazıya dökümü (yerel whisper.cpp, ses bilgisayardan çıkmaz); yazılan metin kaydedilmez |
| **Kayıtta göster** | Basılan kısayollar ve fare tıklamaları · ekrana çizim: kalem, ok, kutu (sunum ve eğitim videoları için) |
| **Paylaşım** | Webhook (n8n, Make, kendi API'n), MinIO / S3, SFTP · kayıt bitince otomatik ya da tek tıkla · dönen bağlantıyı kopyala |
| **Otomasyon** | `ekran-cli`: `record`, `shot`, `trim`, `gif`, `guide`, `share`, `doctor` |
| **Kurulum** | Yönetici izni istemeyen `setup.exe` ya da portable zip · FFmpeg gömülü · Windows açılınca başlat |

<table>
<tr>
<td width="50%"><img src="docs/img/bulaniklastirma.png" alt="Bulanıklaştırma: koddaki API anahtarı ve adres kutularla gizleniyor"></td>
<td width="50%"><img src="docs/img/kirpma.png" alt="Kırpma: iki tutamaçlı zaman çubuğu ve kare önizlemesi"></td>
</tr>
<tr>
<td align="center">Gizlenecek alanları seç; kutular videonun tamamına uygulanır</td>
<td align="center">Baştan ve sondan kırp; önizlemede o anın karesi</td>
</tr>
</table>

## Hızlı başlangıç

1. **[ekran-setup.exe'yi indir](https://github.com/suleymanelbir/ekran/releases/latest/download/ekran-setup.exe)** (kurulum; her zaman en son sürüm) ya da
   [kurulumsuz zip](https://github.com/suleymanelbir/ekran/releases/latest/download/ekran-portable.zip). Windows 10/11, 64 bit.
2. Çalıştır. Simge saat yanındaki tepside belirir.
3. `Ctrl+Shift+R` ile kaydı başlat, aynı kısayolla durdur. Kayıt bitince sağ altta kart çıkar.

| Kısayol | İş |
|---|---|
| `Ctrl+Shift+R` | Tam ekran kaydı başlat / durdur |
| `Ctrl+Shift+A` | Alan seçip kaydet |
| `Ctrl+Shift+E` | Pencere seçip kaydet |
| `Ctrl+Shift+4` | Alan seçip ekran görüntüsü al |
| `Ctrl+Shift+F9` | Kaydı duraklat / sürdür |
| `Ctrl+Shift+F8` | Kayıtta ekrana çiz (kalem, ok, kutu) |

Hepsi Ayarlar → Kısayollar'dan değiştirilebilir. Ayrıntılar: [kullanım kılavuzu](docs/KULLANIM.md).

> [!WARNING]
> **"Windows kişisel bilgisayarınızı korudu" uyarısı mı çıktı?** Bu, ekran'da bir sorun olduğu anlamına gelmez.
> Program henüz kod imzalama sertifikasıyla imzalı değil ve yeni olduğu için Windows onu "tanımıyor";
> az indirilmiş, imzasız her yeni programda bu uyarı çıkar. Sürdürmek için:
>
> 1. Uyarı penceresinde **Ek bilgi**'ye tıkla.
> 2. Görünen **Yine de çalıştır** düğmesine tıkla.
>
> Portable zip'teki `ekran.exe` için de adımlar aynı.

<details>
<summary><b>Neden güvenebilirim? (doğrulama, kurulum yeri, kaldırma)</b></summary>

- ekran açık kaynaklı; kaynak kodunun tamamı bu depoda herkese açık.
- Dosyayı yalnızca bu deponun [Releases](https://github.com/suleymanelbir/ekran/releases/latest) sayfasından indir;
  başka sitelerdeki kopyalara güvenme.
- İndirdiğin dosyayı Releases sayfasındaki SHA-256 özetiyle doğrulayabilirsin:

```powershell
Get-FileHash .\ekran-*-setup.exe -Algorithm SHA256
```

- Kurulum yönetici izni istemez, sistem dosyalarına dokunmaz; `%LOCALAPPDATA%\Programs\ekran` klasörüne kurar.
  Kaldırmak için Ayarlar → Uygulamalar → ekran → Kaldır (ayarların, `%APPDATA%\ekran`, silinmez). Portable zip
  ayarlarını açıldığı klasördeki `veri\` altına yazar.

Uygulamayı dijital olarak imzalamak için çalışıyoruz; imzalı sürümlerde bu uyarı azalacak ya da tamamen kalkacak.
</details>

## Komut satırı ve otomasyon

Kurulu pakette `%LOCALAPPDATA%\Programs\ekran\ekran-cli.exe`:

```powershell
ekran-cli record --duration 60 --audio both --share     # 60 sn kaydet, bitince gönder
ekran-cli record --region 0,0,1280,720 -o demo.mp4       # alan kaydı
ekran-cli record --window "Visual Studio Code" -o d.mp4 # pencere kaydı (başlığın bir parçası yeter)
ekran-cli shot --all -o masaustu.png                     # bütün monitörler tek görüntüde
ekran-cli trim demo.mp4 --start 2 --cut-end 3            # baştan 2, sondan 3 sn kes
ekran-cli gif demo.mp4 --fps 15 --width 640              # GIF
ekran-cli guide demo.mp4                                 # tıklamalardan adım adım rehber
ekran-cli speech-model && ekran-cli guide demo.mp4 --speech --language tr   # konuşma adımların altına
ekran-cli share demo.mp4                                 # ayarlardaki hedefe gönder
ekran-cli doctor                                         # FFmpeg, monitörler, kodlayıcı, mikrofonlar
```

**Webhook / n8n:** video `multipart/form-data` ile POST edilir (`data` dosya; `filename`, `size`, `duration`,
`created_at` alanları). Sunucu `{"url": "..."}` döndürürse bağlantı kartta kopyalanabilir. n8n'de
Webhook → (S3, Drive, Nextcloud, Slack…) → Respond to Webhook akışı yeterli.
Ayrıntılar: [kılavuz → Paylaşım](docs/KULLANIM.md#paylaşım-webhook--n8n-minio--s3-sftp).

## Hangi araç ne zaman?

ekran her işi yapmaya çalışmaz; hızlı kayıt + düzenle + kendi sunucuna gönder akışına odaklanır.

| İhtiyaç | Uygun araç |
|---|---|
| Tek kısayolla kayıt, kırp / GIF / gizle, kendi sunucuna otomatik gönderim, betikleme | **ekran** |
| Canlı yayın, sahneler, birden çok kaynağı karıştırma | OBS Studio |
| Çok sayıda yükleme hedefi, gelişmiş ekran görüntüsü düzenleme | ShareX |
| Kare kare GIF düzenleme | ScreenToGif |

## Nasıl çalışır?

Araştırmak ya da katkı vermek isteyenler için kısa harita:

- **Arayüz:** Python 3.12 + PySide6 (Qt 6) tepsi uygulaması. Pencereler kendi kayıtlarına girmez
  (`SetWindowDisplayAffinity`).
- **Görüntü:** FFmpeg alt süreci. `ddagrab` (Desktop Duplication, ekran kartında) olmazsa `gdigrab`.
  Kodlayıcı sırası `h264_nvenc` → `h264_qsv` → `h264_amf` → `libx264`; ilk çalışan seçilir.
- **Ses:** sistem sesi WASAPI loopback ile (PyAudioWPatch) yakalanıp adlandırılmış kanaldan FFmpeg'e akar;
  varsayılan aygıt değişince akış yeniden açılır. Mikrofon FFmpeg `dshow` girişiyle; seviye `astats` ile ölçülür.
- **Duraklat / sürdür:** her ara ayrı bir parça; durdurunca `concat` ile yeniden kodlamadan birleşir
  (parçalar aynı zaman ölçeğiyle yazılır).
- **Paylaşım:** S3 için AWS Signature V4 ve imzalı bağlantılar, bağımlılıksız; SFTP için Windows OpenSSH.
- **Testler:** 280+ pytest; Qt testleri ekransız (offscreen) çalışır.

```
src/ekran/
  recorder/   kayıt motoru (FFmpeg komutu, monitörler, ses)
  ui/         tepsi, seçiciler, kayıt çubuğu, kart, kırpma, bulanıklaştırma, ayarlar
  share/      webhook, S3, SFTP
  convert.py  GIF, kırpma, birleştirme, bulanıklaştırma
  cli.py      ekran-cli
```

## Geliştirme

Gerekenler: Python 3.12, FFmpeg (PATH'te ya da `EKRAN_FFMPEG` ile).

```powershell
winget install --id Python.Python.3.12 -e --scope user
winget install --id Gyan.FFmpeg -e
```

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest
```

Paketi kendin üretmek için: [installer/README.md](installer/README.md). README görselleri
`tools/readme_images.py` ile üretilir (gerçek ekran kullanılmaz).

## Yol haritası

- [x] Kayıt motoru, tepsi uygulaması, alan / pencere seçici
- [x] `setup.exe` ve portable zip
- [x] Paylaşım: webhook (n8n), MinIO / S3, SFTP
- [x] GIF, bulanıklaştırma, tuş / tıklama gösterimi, kırpma, duraklat / sürdür, ekran görüntüsü
- [x] Kayıtta köşede kamera görüntüsü, kayıt sırasında ekrana çizim (ok, kutu, kalem)
- [x] Tıklamalardan adım adım rehber; bulanıklaştırmada zaman aralığı ve boyutlandırma
- [x] Rehbere sesin yazıya dökümü, tıklanan düğmenin adı ve düzenleme ekranı
- [x] İngilizce arayüz, yeni sürüm bildirimi
- [ ] Kod imzalama (SmartScreen uyarısı olmadan kurulum)
- [ ] winget paketi (gönderildi, Microsoft incelemesinde: [packaging/winget](packaging/winget)), Scoop
- [ ] Linux (x11grab / PipeWire): katkıya açık

Ayrıntılı yapılacaklar ve test notları: [TODO.md](TODO.md). Hata ve öneriler için
[issue açabilirsin](https://github.com/suleymanelbir/ekran/issues/new/choose).

## English

**ekran** ("screen" in Turkish) is a lightweight, open-source (MIT) screen recorder for Windows 10/11.

- One hotkey to record full screen, a region or a window; `Ctrl+Shift+4` for a screenshot to the clipboard.
- Built-in post-recording tools: frame-accurate trim, GIF export, blur / pixelate / black-box redaction
  (resizable boxes, optionally limited to a time range), rename.
- While recording: a round webcam bubble in the corner, on-screen drawing (pen, arrow, box), key and click display.
- Step-by-step guides: clicks and shortcuts during recording become an HTML / Markdown guide with marked
  screenshots and the clicked element's name ("Click the “Save” button"), each step linked to its moment in
  the video. Edit, reorder or delete steps before saving; optionally transcribe your narration into the
  step descriptions, fully offline (whisper.cpp). Typed text is never saved.
- Auto-upload to **your own** infrastructure: webhook (n8n), MinIO / S3-compatible storage, SFTP.
- Scriptable CLI: `ekran-cli record --duration 60 --share`, `shot`, `trim`, `gif`, `share`.
- GPU capture (Desktop Duplication) and hardware encoders (NVENC, Quick Sync, AMF); system audio via WASAPI loopback.
- No telemetry, no account, no watermark. Secrets are encrypted at rest with DPAPI. The only network calls are
  uploads you configure and an optional once-a-day check of the latest version number on GitHub.

The interface is available in **English and Turkish** (follows the Windows display language; switch it in
Settings → General → Language). Issues and pull requests in English are welcome.
**[Download ekran-setup.exe](https://github.com/suleymanelbir/ekran/releases/latest/download/ekran-setup.exe)** (always the latest version) · [portable zip](https://github.com/suleymanelbir/ekran/releases/latest/download/ekran-portable.zip) · [all releases](https://github.com/suleymanelbir/ekran/releases)

## Code signing policy

> Kod imzalama politikası. Windows sürümlerinin SignPath Foundation ile imzalanması için başvuru aşamasındayız;
> şu anki sürümler henüz imzalı değil.

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org).

**Roller / Team roles**

| Rol / Role | Kişi / Member |
|---|---|
| Committers and reviewers (kodu yazan ve inceleyen) | [Süleyman Elbir](https://github.com/suleymanelbir) |
| Approvers (her imzalama isteğini onaylayan) | [Süleyman Elbir](https://github.com/suleymanelbir) |

Yalnızca bu depodaki kaynak koddan GitHub Actions ile derlenen dosyalar imzalanır. Dışarıdan gelen her katkı
(pull request) birleştirilmeden önce incelenir. Depoya erişimi olan herkes iki adımlı doğrulama (2FA) kullanır.

Only binaries built by GitHub Actions from the source code in this repository are signed. Every external
contribution (pull request) is reviewed before it is merged. All team members use multi-factor authentication.

**Gizlilik / Privacy**

This program will not transfer any information to other networked systems unless specifically requested by
the user or the person installing or operating it. Ayrıntılar:

- **Güncelleme denetimi / Update check:** ekran açılışta GitHub'a (`api.github.com`) en son sürümün numarasını
  sorar; hiçbir kişisel bilgi ya da kayıt gönderilmez. Ayarlar → Genel → "Yeni sürüm çıkınca haber ver" ile
  kapatılabilir. / On start-up ekran asks GitHub for the latest version number; no personal data or recordings
  are sent. It can be turned off in Settings → General.
- **Paylaşım / Sharing:** Kayıtlar yalnızca kullanıcı Paylaşım sekmesinde kendi webhook, S3 ya da SFTP
  sunucusunu ayarlarsa ve yalnızca o sunucuya gönderilir. / Recordings are sent only to a webhook, S3 or SFTP
  server that the user configures in the Sharing tab.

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
- **[Veilo Ofis](https://veilo.tr/)**: Windows PDF ve Word/Excel araçları: Word'e ve PDF'e çevir, birleştir, sıkıştır, OCR, kişisel verileri gizle, toplu belge, e-imzalı dosya aç.
- **[Mümin Kur'an](https://play.google.com/store/apps/details?id=com.selbir.hafizapp)**: Android uygulaması (Google Play).
- **[Tecvid Okulu](https://play.google.com/store/apps/details?id=com.selbir.tecvidokulu)**: Android uygulaması (Google Play).
