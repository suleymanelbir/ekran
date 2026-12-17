"""Ayarlar ve varsayılan yollar."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

from ekran import secret


def videos_dir() -> Path:
    """Kullanıcının Videolar klasörü (Windows'ta taşınmış olsa bile doğru yolu verir)."""
    if sys.platform == "win32":
        try:
            import ctypes
            import uuid
            from ctypes import wintypes

            # FOLDERID_Videos
            guid = uuid.UUID("{18989B1D-99B5-455B-841C-AB7C74E4DDFC}")

            class GUID(ctypes.Structure):
                _fields_ = [("data", ctypes.c_byte * 16)]

            g = GUID()
            ctypes.memmove(ctypes.byref(g), guid.bytes_le, 16)
            out = ctypes.c_wchar_p()
            shell32 = ctypes.windll.shell32
            shell32.SHGetKnownFolderPath.argtypes = [
                ctypes.POINTER(GUID), wintypes.DWORD, wintypes.HANDLE,
                ctypes.POINTER(ctypes.c_wchar_p),
            ]
            if shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(out)) == 0:
                path = Path(out.value)
                ctypes.windll.ole32.CoTaskMemFree(out)
                return path
        except (OSError, AttributeError, ValueError):
            # Shell API erişilemezse varsayılan yola düş
            return Path.home() / "Videos"
    return Path.home() / "Videos"


PORTABLE_MARKER = "portable.txt"


def config_dir() -> Path:
    """Ayar ve günlük klasörü. Taşınabilir pakette (exe yanında portable.txt) uygulamanın yanında."""
    from ekran.project import app_dir

    app = app_dir()
    if getattr(sys, "frozen", False) and (app / PORTABLE_MARKER).is_file():
        return app / "veri"
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    return Path(base) / "ekran"


SETTINGS_FILE = "ayarlar.json"
# Kullanıcının arayüzden değiştirdiği, diske yazılan alanlar
_SAVED_FIELDS = (
    "audio", "quality", "hotkey", "region_hotkey", "window_hotkey", "shot_hotkey", "pause_hotkey", "draw_hotkey", "output_dir",
    "webhook_url", "webhook_token", "show_keys", "share_target", "fps", "name_template", "countdown", "gif_fps", "gif_width",
    "s3_endpoint", "s3_region", "s3_bucket", "s3_access_key", "s3_secret_key", "s3_prefix",
    "s3_public_url",
    "sftp_host", "sftp_port", "sftp_user", "sftp_dir", "sftp_key", "sftp_public_url",
    "update_last", "update_seen", "language", "camera", "camera_size",
    "speech_model", "speech_language",
)
SHARE_TARGET_KEYS = ("webhook", "s3", "sftp")
# Açık/kapalı seçenekler (JSON'da true/false)
SECRET_FIELDS = ("webhook_token", "s3_secret_key")  # diskte DPAPI ile şifreli (secret.py)
_BOOL_FIELDS = ("share_enabled", "share_auto", "show_clicks", "record_steps", "speech", "show_cursor", "ask_name",
                "update_check", "click_records")
FPS_CHOICES = ("auto", "15", "30", "60")
COUNTDOWN_CHOICES = ("0", "3", "5", "10")
GIF_FPS_CHOICES = ("5", "10", "15", "20")
GIF_WIDTH_CHOICES = ("480", "640", "960", "1280")
KEY_MODES = ("off", "shortcuts", "all")

AUDIO_MODES = ("none", "mic", "system", "both")
# Kalite → CRF/CQ (düşük sayı = daha net, daha büyük dosya)
QUALITY_CRF = {"low": 30, "medium": 23, "high": 18}
DEFAULT_HOTKEY = "Ctrl+Shift+R"
DEFAULT_REGION_HOTKEY = "Ctrl+Shift+A"  # A: Alan
# Ctrl+Shift+W tarayıcılarda pencere kapatır; onun yerine E
DEFAULT_WINDOW_HOTKEY = "Ctrl+Shift+E"
# macOS'taki Cmd+Shift+4 gibi; Ctrl+Shift+S birçok uygulamada "Farklı kaydet"
DEFAULT_SHOT_HOTKEY = "Ctrl+Shift+4"
# Ctrl+Shift+P VS Code ve tarayıcılarda kullanılıyor
DEFAULT_PAUSE_HOTKEY = "Ctrl+Shift+F9"
# Ctrl+Shift+D tarayıcılarda ve VS Code'da dolu; duraklatmanın yanında
DEFAULT_DRAW_HOTKEY = "Ctrl+Shift+F8"


@dataclass
class Settings:
    output_dir: Path = field(default_factory=lambda: videos_dir() / "ekran")
    hotkey: str = DEFAULT_HOTKEY             # tam ekran kaydı başlat/durdur
    region_hotkey: str = DEFAULT_REGION_HOTKEY  # alan seçip kaydet (kayıttayken durdurur)
    window_hotkey: str = DEFAULT_WINDOW_HOTKEY  # pencere seçip kaydet (kayıttayken durdurur)
    shot_hotkey: str = DEFAULT_SHOT_HOTKEY      # alan seçip ekran görüntüsü (PNG + pano)
    pause_hotkey: str = DEFAULT_PAUSE_HOTKEY    # kaydı duraklat / sürdür
    draw_hotkey: str = DEFAULT_DRAW_HOTKEY      # kayıtta ekrana çizim aç / kapat
    fps: str = "auto"         # auto (yönteme göre: ddagrab 30, gdigrab 15) | 15 | 30 | 60
    show_cursor: bool = True  # fare imleci videoda görünsün
    name_template: str = "ekran_{tarih}_{saat}"  # dosya adı kalıbı (naming.py)
    ask_name: bool = False    # kayıt bitince kartta ad kutusu açık gelsin
    click_records: bool = False  # tepsi simgesine sol tık: False menüyü açar, True kaydı başlatır/durdurur
    countdown: str = "0"      # kayıt öncesi geri sayım, saniye ("0" kapalı)
    gif_fps: str = "10"       # GIF kare/sn
    gif_width: str = "960"    # GIF en fazla genişlik (px; küçük video büyütülmez)
    audio: str = "system"  # none | mic | system | both
    quality: str = "medium"  # low | medium | high
    # Paylaşım (webhook, ör. n8n). Varsayılan kapalı; hiçbir şey kendiliğinden gönderilmez.
    share_enabled: bool = False
    webhook_url: str = ""
    webhook_token: str = ""   # isteğe bağlı; Authorization başlığı olarak gönderilir
    share_auto: bool = False  # kayıt bitince sormadan gönder
    share_target: str = "webhook"  # webhook | s3 | sftp
    # MinIO / S3 uyumlu depolama
    s3_endpoint: str = ""
    s3_region: str = "us-east-1"
    s3_bucket: str = ""
    s3_access_key: str = ""
    s3_secret_key: str = ""
    s3_prefix: str = ""
    s3_public_url: str = ""
    # SFTP (OpenSSH scp, yalnız anahtarla)
    sftp_host: str = ""
    sftp_port: str = "22"
    sftp_user: str = ""
    sftp_dir: str = ""
    sftp_key: str = ""
    sftp_public_url: str = ""
    # Kayıtta tuş/tıklama gösterimi (videoya girer). Varsayılan kapalı.
    show_keys: str = "off"    # off | shortcuts (yalnız kısayollar) | all (her tuş)
    show_clicks: bool = False
    record_steps: bool = False  # rehber için tıklamaları ve kısayolları yan dosyaya yaz
    speech: bool = False  # rehberde konuşmayı yazıya dök (transcribe.py, yerel whisper)
    speech_model: str = "base"  # base | small
    speech_language: str = "auto"  # auto | tr | en
    # Kayıtta köşede kamera: "" kapalı, "auto" ilk kamera, ya da aygıt adı (camera.py)
    camera: str = ""
    camera_size: str = "medium"  # small | medium | large
    # Yeni sürüm denetimi (update.py): günde en fazla bir kez GitHub'a son sürümü sorar
    update_check: bool = True
    update_last: str = ""     # son denetim (Unix zamanı)
    update_seen: str = ""     # bildirimi gösterilmiş en son sürüm (aynı sürüm için tekrar sorulmaz)
    language: str = "auto"    # auto (Windows'un dili) | tr | en; değişiklik yeniden başlatınca geçerli

    @property
    def countdown_seconds(self) -> int:
        return int(self.countdown) if self.countdown in COUNTDOWN_CHOICES else 0

    @property
    def fps_value(self) -> int | None:
        return None if self.fps == "auto" else int(self.fps)

    @property
    def crf(self) -> int:
        return QUALITY_CRF.get(self.quality, QUALITY_CRF["medium"])

    @classmethod
    def load(cls, folder: Path | None = None) -> Settings:
        s = cls()
        path = (folder or config_dir()) / SETTINGS_FILE
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return s  # dosya yok ya da bozuk: varsayılanlar
        if not isinstance(data, dict):
            return s
        for key in _SAVED_FIELDS:
            value = data.get(key)
            if isinstance(value, str) and key in SECRET_FIELDS:
                value = secret.unprotect(value)
            if isinstance(value, str) and value.strip():
                setattr(s, key, Path(value) if key == "output_dir" else value.strip())
        for key in _BOOL_FIELDS:
            if isinstance(data.get(key), bool):
                setattr(s, key, data[key])
        if s.audio not in AUDIO_MODES:
            s.audio = "system"
        if s.quality not in QUALITY_CRF:
            s.quality = "medium"
        if s.fps not in FPS_CHOICES:
            s.fps = "auto"
        if s.countdown not in COUNTDOWN_CHOICES:
            s.countdown = "0"
        if s.gif_fps not in GIF_FPS_CHOICES:
            s.gif_fps = "10"
        if s.gif_width not in GIF_WIDTH_CHOICES:
            s.gif_width = "960"
        from ekran import naming

        if naming.check_template(s.name_template):
            s.name_template = naming.DEFAULT_TEMPLATE
        if s.share_target not in SHARE_TARGET_KEYS:
            s.share_target = "webhook"
        if s.show_keys not in KEY_MODES:
            s.show_keys = "off"
        if s.language not in ("auto", "tr", "en"):
            s.language = "auto"
        if s.camera_size not in ("small", "medium", "large"):
            s.camera_size = "medium"
        if s.speech_model not in ("base", "small"):
            s.speech_model = "base"
        if s.speech_language not in ("auto", "tr", "en"):
            s.speech_language = "auto"
        return s

    def save(self, folder: Path | None = None) -> None:
        folder = folder or config_dir()
        folder.mkdir(parents=True, exist_ok=True)
        data: dict[str, object] = {key: str(getattr(self, key)) for key in _SAVED_FIELDS}
        data.update({key: bool(getattr(self, key)) for key in _BOOL_FIELDS})
        for key in SECRET_FIELDS:
            data[key] = secret.protect(str(getattr(self, key)))
        (folder / SETTINGS_FILE).write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
