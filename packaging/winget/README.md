# winget paketi

`winget install SuleymanElbir.ekran` ile kurulabilmesi için manifestler
[microsoft/winget-pkgs](https://github.com/microsoft/winget-pkgs) deposuna pull request olarak gönderilir.
Bu klasör, gönderilen manifestlerin kopyasıdır.

| Dosya | Ne için |
|---|---|
| `SuleymanElbir.ekran.yaml` | Sürüm ve varsayılan dil |
| `SuleymanElbir.ekran.installer.yaml` | Kurulum dosyası adresi, SHA-256, Inno Setup, kullanıcı kurulumu |
| `SuleymanElbir.ekran.locale.en-US.yaml` | İngilizce tanıtım (varsayılan) |
| `SuleymanElbir.ekran.locale.tr-TR.yaml` | Türkçe tanıtım |

## Doğrulama

```powershell
winget validate --manifest packaging\winget\manifests\s\SuleymanElbir\ekran\0.5.0
```

## İlk gönderim

1. GitHub'da `microsoft/winget-pkgs` deposunu forkla.
2. `manifests/s/SuleymanElbir/ekran/0.4.0/` klasörünü bu klasördeki dosyalarla oluştur.
3. Pull request aç. Otomatik denetimler kurulumu sanal makinede dener; onaydan sonra
   `winget install SuleymanElbir.ekran` çalışır (genelde birkaç gün).

Ya da [wingetcreate](https://github.com/microsoft/winget-create) ile tek komut:

```powershell
wingetcreate submit packaging\winget\manifests\s\SuleymanElbir\ekran\0.5.0 --token <GitHub belirteci>
```

## Yeni sürüm

GitHub'da sürüm yayımlandıktan sonra:

```powershell
wingetcreate update SuleymanElbir.ekran --version 0.5.0 --urls https://github.com/suleymanelbir/ekran/releases/download/v0.5.0/ekran-0.5.0-setup.exe --submit --token <GitHub belirteci>
```

`wingetcreate` SHA-256'yı kendisi hesaplar. Kurucunun `AppId`'si (`installer/ekran.iss`) değişmemeli:
winget sürümleri bu kimlikle (`ProductCode`) eşleştirir.
