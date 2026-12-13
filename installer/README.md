# installer

`setup.exe` (sihirbazlı kurulum) ve portable zip üretimi.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev,build]"
```

```powershell
winget install --id JRSoftware.InnoSetup -e --scope user
```

```powershell
powershell -ExecutionPolicy Bypass -File installer\build.ps1
```

Çıktılar `dist\` altında:

- `dist\ekran\`: PyInstaller klasörü (`ekran.exe` tepsi uygulaması, `ekran-cli.exe` komut satırı,
  `ffmpeg\ffmpeg.exe`, `licenses\`)
- `dist\ekran-<sürüm>-portable.zip`: kurulumsuz kullanım. İçindeki `portable.txt` dosyası varken
  ayarlar ve günlük `%APPDATA%` yerine uygulamanın yanındaki `veri\` klasörüne yazılır.
- `dist\ekran-<sürüm>-setup.exe`: yönetici izni istemez, `%LOCALAPPDATA%\Programs\ekran` klasörüne
  kurar. Başlat menüsü kısayolu, isteğe bağlı masaüstü kısayolu ve "Windows açılınca başlat"
  (HKCU\...\Run) seçeneği var. Kaldırınca kayıt silinir; ayarlar (`%APPDATA%\ekran`) kalır.

## Dosyalar

| Dosya | Görev |
|---|---|
| `build.ps1` | Hepsini sırayla yapar |
| `ekran.spec` | PyInstaller tanımı (iki exe, tek klasör) |
| `run_gui.py`, `run_cli.py` | PyInstaller giriş noktaları |
| `make_assets.py` | `build\ekran.ico`, sürüm bilgisi ve kurucunun son sayfa bağlantısını üretir; `--readme` ile README'deki "Diğer projelerimiz" bölümünü yeniler |
| `ekran.iss` | Inno Setup betiği |
| `licenses\THIRD_PARTY.txt` | Pakete giren üçüncü taraf bileşenlerin lisans bildirimi |

## FFmpeg

`vendor\ffmpeg\` boşsa `build.ps1` PATH'teki `ffmpeg.exe`'yi (winget kurulumunun bağlantısını
izleyerek) yanındaki `LICENSE` ve `README.txt` ile birlikte oraya kopyalar. Başka bir derleme için:
`build.ps1 -FFmpeg C:\yol\ffmpeg.exe` (aynı klasörün bir üstünde `LICENSE` ve `README.txt` olmalı).
Bu dosyalar depoya girmez.

## "Diğer projelerimiz"

İçerik `src\ekran\data\projects.json` dosyasında. Hakkında penceresi, kurucunun son sayfası
(`installer` bölümü) ve README bu dosyadan beslenir. Değiştirdikten sonra:

```powershell
.\.venv\Scripts\python.exe installer\make_assets.py --readme
```
