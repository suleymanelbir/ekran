<#
.SYNOPSIS
  ekran'ı paketler: dist\ekran\ (PyInstaller), dist\ekran-<sürüm>-portable.zip ve
  dist\ekran-<sürüm>-setup.exe (Inno Setup).

.DESCRIPTION
  Gerekenler: proje .venv'i (pip install -e ".[dev,build]"), Inno Setup 6
  (winget install --id JRSoftware.InnoSetup -e --scope user) ve FFmpeg.

  FFmpeg vendor\ffmpeg\ içinde yoksa PATH'teki (ya da -FFmpeg ile verilen) ffmpeg.exe,
  yanındaki LICENSE ve README.txt ile birlikte oraya kopyalanır.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File installer\build.ps1
#>
param(
    [string]$FFmpeg = "",       # ffmpeg.exe yolu (boşsa vendor\ffmpeg ya da PATH)
    [switch]$SkipSetup          # yalnız PyInstaller + zip
)

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
$Py = Join-Path $Root ".venv\Scripts\python.exe"
$Build = Join-Path $Root "build"
$Dist = Join-Path $Root "dist"
$Vendor = Join-Path $Root "vendor\ffmpeg"

function Step($text) { Write-Host "==> $text" -ForegroundColor Cyan }

# --- FFmpeg --------------------------------------------------------------
Step "FFmpeg"
if (-not (Test-Path (Join-Path $Vendor "ffmpeg.exe"))) {
    if (-not $FFmpeg) {
        $cmd = Get-Command ffmpeg -ErrorAction SilentlyContinue
        if (-not $cmd) { throw "FFmpeg bulunamadı. -FFmpeg ile ffmpeg.exe yolunu verin." }
        $FFmpeg = $cmd.Source
    }
    $item = Get-Item $FFmpeg
    if ($item.LinkType -eq "SymbolicLink") { $item = Get-Item ($item.Target | Select-Object -First 1) }
    $buildDir = Split-Path (Split-Path $item.FullName)   # ...\ffmpeg-x-full_build
    New-Item -ItemType Directory -Force $Vendor | Out-Null
    Copy-Item $item.FullName (Join-Path $Vendor "ffmpeg.exe")
    foreach ($f in "LICENSE", "README.txt") {
        $src = Join-Path $buildDir $f
        if (-not (Test-Path $src)) { throw "FFmpeg lisans dosyası yok: $src" }
        Copy-Item $src $Vendor
    }
    Write-Host "   $($item.FullName) kopyalandı"
}
foreach ($f in "ffmpeg.exe", "LICENSE", "README.txt") {
    if (-not (Test-Path (Join-Path $Vendor $f))) { throw "vendor\ffmpeg\$f eksik" }
}

# --- simge, sürüm bilgisi --------------------------------------------------
Step "Simge ve sürüm bilgisi"
$Version = (& $Py -I (Join-Path $Root "installer\make_assets.py") $Build | Select-Object -Last 1).Trim()
if ($LASTEXITCODE -ne 0) { throw "make_assets başarısız" }
Write-Host "   sürüm $Version"

# --- PyInstaller -----------------------------------------------------------
Step "PyInstaller"
$App = Join-Path $Dist "ekran"
if (Test-Path $App) { Remove-Item -Recurse -Force $App }
& $Py -m PyInstaller --noconfirm --clean --log-level WARN `
    --distpath $Dist --workpath (Join-Path $Build "pyinstaller") `
    (Join-Path $Root "installer\ekran.spec")
if ($LASTEXITCODE -ne 0) { throw "PyInstaller başarısız" }

# --- FFmpeg ve lisanslar ---------------------------------------------------
Step "FFmpeg ve lisans dosyaları"
New-Item -ItemType Directory -Force (Join-Path $App "ffmpeg") | Out-Null
Copy-Item (Join-Path $Vendor "ffmpeg.exe") (Join-Path $App "ffmpeg\ffmpeg.exe")
$Lic = Join-Path $App "licenses"
New-Item -ItemType Directory -Force $Lic | Out-Null
Copy-Item (Join-Path $Root "LICENSE") (Join-Path $Lic "LICENSE")
Copy-Item (Join-Path $Root "LICENSE") (Join-Path $Lic "LICENSE.txt")
Copy-Item (Join-Path $Root "installer\licenses\THIRD_PARTY.txt") $Lic
Copy-Item (Join-Path $Root "installer\licenses\LGPL-3.0.txt") $Lic
Copy-Item (Join-Path $Vendor "LICENSE") (Join-Path $Lic "FFmpeg-LICENSE.txt")
Copy-Item (Join-Path $Vendor "README.txt") (Join-Path $Lic "FFmpeg-README.txt")
$base = (& $Py -I -c "import sys; print(sys.base_prefix)").Trim()
Copy-Item (Join-Path $base "LICENSE.txt") (Join-Path $Lic "Python-LICENSE.txt")
$pa = Get-ChildItem (Join-Path $Root ".venv\Lib\site-packages") -Directory -Filter "pyaudiowpatch-*.dist-info" |
    Select-Object -First 1
if ($pa) { Copy-Item (Join-Path $pa.FullName "licenses\LICENSE.txt") (Join-Path $Lic "PyAudioWPatch-LICENSE.txt") }

# Paketlenmiş uygulama açılıyor mu (doctor FFmpeg'i ve Qt'yi bulmalı)
Step "Duman testi: ekran-cli doctor"
& (Join-Path $App "ekran-cli.exe") doctor | Select-Object -First 4 | ForEach-Object { Write-Host "   $_" }

# --- portable zip ----------------------------------------------------------
Step "Portable zip"
$Stage = Join-Path $Build "portable\ekran"
if (Test-Path (Split-Path $Stage)) { Remove-Item -Recurse -Force (Split-Path $Stage) }
New-Item -ItemType Directory -Force (Split-Path $Stage) | Out-Null
Copy-Item -Recurse $App $Stage
Set-Content -Encoding utf8 (Join-Path $Stage "portable.txt") @"
Bu dosya varken ekran ayarlarını ve günlüğünü bu klasördeki "veri" klasöründe tutar.
Silerseniz %APPDATA%\ekran kullanılır.
"@
$Zip = Join-Path $Dist "ekran-$Version-portable.zip"
if (Test-Path $Zip) { Remove-Item $Zip }
Compress-Archive -Path $Stage -DestinationPath $Zip -CompressionLevel Optimal
Write-Host "   $Zip ($([math]::Round((Get-Item $Zip).Length / 1MB)) MB)"

# --- setup.exe -------------------------------------------------------------
if (-not $SkipSetup) {
    Step "Inno Setup"
    $iscc = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"),
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
    ) | Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $iscc) { throw "Inno Setup 6 bulunamadı (winget install --id JRSoftware.InnoSetup -e --scope user)" }
    & $iscc /Q "/DAppVersion=$Version" "/DSourceDir=$App" "/DOutputDir=$Dist" `
        "/DIconFile=$(Join-Path $Build 'ekran.ico')" "/DLinksFile=$(Join-Path $Build 'installer_links.iss')" `
        (Join-Path $Root "installer\ekran.iss")
    if ($LASTEXITCODE -ne 0) { throw "ISCC başarısız" }
    $Setup = Join-Path $Dist "ekran-$Version-setup.exe"
    Write-Host "   $Setup ($([math]::Round((Get-Item $Setup).Length / 1MB)) MB)"
}

Step "Bitti"
