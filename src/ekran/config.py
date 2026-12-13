"""Ayarlar ve varsayılan yollar."""

from __future__ import annotations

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


def config_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    return Path(base) / "ekran"


@dataclass
class Settings:
    output_dir: Path = field(default_factory=lambda: videos_dir() / "ekran")
    hotkey: str = "Ctrl+Shift+R"
    fps: int = 30
    # Paylaşım (webhook) varsayılan olarak kapalı; 3. adımda doldurulacak
    share_enabled: bool = False
    webhook_url: str = ""
