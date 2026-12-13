# ekran

Windows öncelikli, açık kaynak (MIT) ekran kaydedici. Python + FFmpeg + PySide6.

> Durum: erken geliştirme (0.1.0.dev0). Tepsi uygulaması ve komut satırı çalışıyor;
> alan/pencere seçici, GIF ve paylaşım henüz yok.

## Kullanım

Tepsi uygulaması:

```powershell
.\.venv\Scripts\ekran-gui.exe
```

- `Ctrl+Shift+R` ya da tepsi simgesine sol tık: kaydı başlat / durdur
- Kayıt sürerken ekranın üstünde süre ve **Durdur** düğmesi olan bir çubuk durur
  (sürüklenebilir, videoya girmez)
- Kayıt bitince sağ altta: **Klasörü aç**, **Kopyala** (videoyu panoya dosya olarak koyar);
  dosya adına tıklamak videoyu açar
- Sağ tık menüsü: kayıt klasörü, çıkış. Günlük: `%APPDATA%\ekran\ekran.log`

Komut satırı:

```powershell
.\.venv\Scripts\ekran.exe record --duration 10
```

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
3. Webhook (n8n)
4. Ekstralar: MinIO/SFTP, GIF, bulanıklaştırma kutuları, tuş gösterimi

Ayrıntılı yapılacaklar ve test notları: [TODO.md](TODO.md)

## Lisans

MIT. FFmpeg ayrı bir projedir ve kendi lisansıyla (LGPL/GPL) dağıtılır.
