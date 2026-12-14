# Katkı rehberi

ekran'a katkı vermek istediğin için teşekkürler. Hata bildirimi, öneri, belge düzeltmesi ve kod katkısı
hepsi değerli. Türkçe ya da İngilizce yazabilirsin.

## Nereden başlamalı?

- Açık işler: [issues](https://github.com/suleymanelbir/ekran/issues) ve [TODO.md](TODO.md).
- Katkıya en açık alanlar: **Linux desteği** (x11grab / PipeWire yakalama, PulseAudio / PipeWire ses),
  kayıtta kamera görüntüsü, kayıt sırasında ekrana çizim, çeviriler.
- Büyük bir değişiklikten önce bir issue açıp yaklaşımı konuşmak işini kolaylaştırır.

## Geliştirme ortamı

```powershell
winget install --id Python.Python.3.12 -e --scope user
winget install --id Gyan.FFmpeg -e
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Uygulamayı çalıştırmak: `.\.venv\Scripts\ekran-gui.exe` · komut satırı: `.\.venv\Scripts\ekran.exe doctor`

## Değişiklik göndermeden önce

```powershell
.\.venv\Scripts\ruff.exe check src tests tools
.\.venv\Scripts\python.exe -m pytest -q
```

- Yeni davranış için test ekle. Arayüz testleri ekransız (offscreen) çalışır; `qapp` ve `wait_until`
  yardımcıları `tests/conftest.py` içinde.
- Gerçek donanım gerektiren kısımları (ekran kartı, ses aygıtı) testte taklit et; örnekler
  `tests/test_recorder.py` ve `tests/test_audio.py` içinde.
- Arayüz metinleri Türkçe; kod içi yorumlar da Türkçe. Kullanıcıya görünen metinlerde sade dil.
- Arayüzü değiştirdiysen PR'a ekran görüntüsü ekle; README görselleri `tools/readme_images.py` ile üretilir.

## Kod haritası

| Klasör | İçerik |
|---|---|
| `src/ekran/recorder/` | FFmpeg komutu, monitör ve ekran kartı yoklama, ses (WASAPI loopback, dshow) |
| `src/ekran/ui/` | Tepsi, alan / pencere seçici, kayıt çubuğu, kart, kırpma, bulanıklaştırma, ayarlar |
| `src/ekran/share/` | Webhook, S3 (Signature V4), SFTP |
| `src/ekran/convert.py` | GIF, kırpma, birleştirme, bulanıklaştırma |
| `src/ekran/cli.py` | `ekran-cli` komutları |
| `installer/` | PyInstaller + Inno Setup paketleme |

## Lisans

Gönderdiğin katkılar projenin [MIT lisansı](LICENSE) altında yayımlanır.
