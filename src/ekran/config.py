"""Ayarlar ve varsayılan yollar."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path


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
    "audio", "quality", "hotkey", "region_hotkey", "output_dir",
    "webhook_url", "webhook_token", "show_keys",
)
# Açık/kapalı seçenekler (JSON'da true/false)
_BOOL_FIELDS = ("share_enabled", "share_auto", "show_clicks")
KEY_MODES = ("off", "shortcuts", "all")

AUDIO_MODES = ("none", "mic", "system", "both")
# Kalite → CRF/CQ (düşük sayı = daha net, daha büyük dosya)
QUALITY_CRF = {"low": 30, "medium": 23, "high": 18}
DEFAULT_HOTKEY = "Ctrl+Shift+R"
DEFAULT_REGION_HOTKEY = "Ctrl+Shift+A"  # A: Alan


@dataclass
class Settings:
    output_dir: Path = field(default_factory=lambda: videos_dir() / "ekran")
    hotkey: str = DEFAULT_HOTKEY             # tam ekran kaydı başlat/durdur
    region_hotkey: str = DEFAULT_REGION_HOTKEY  # alan seçip kaydet (kayıttayken durdurur)
    fps: int = 30
    audio: str = "system"  # none | mic | system | both
    quality: str = "medium"  # low | medium | high
    # Paylaşım (webhook, ör. n8n). Varsayılan kapalı; hiçbir şey kendiliğinden gönderilmez.
    share_enabled: bool = False
    webhook_url: str = ""
    webhook_token: str = ""   # isteğe bağlı; Authorization başlığı olarak gönderilir
    share_auto: bool = False  # kayıt bitince sormadan gönder
    # Kayıtta tuş/tıklama gösterimi (videoya girer). Varsayılan kapalı.
    show_keys: str = "off"    # off | shortcuts (yalnız kısayollar) | all (her tuş)
    show_clicks: bool = False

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
            if isinstance(value, str) and value.strip():
                setattr(s, key, Path(value) if key == "output_dir" else value.strip())
        for key in _BOOL_FIELDS:
            if isinstance(data.get(key), bool):
                setattr(s, key, data[key])
        if s.audio not in AUDIO_MODES:
            s.audio = "system"
        if s.quality not in QUALITY_CRF:
            s.quality = "medium"
        if s.show_keys not in KEY_MODES:
            s.show_keys = "off"
        return s

    def save(self, folder: Path | None = None) -> None:
        folder = folder or config_dir()
        folder.mkdir(parents=True, exist_ok=True)
        data: dict[str, object] = {key: str(getattr(self, key)) for key in _SAVED_FIELDS}
        data.update({key: bool(getattr(self, key)) for key in _BOOL_FIELDS})
        (folder / SETTINGS_FILE).write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
