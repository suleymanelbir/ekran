"""Windows açılınca başlatma: HKCU\\...\\Run altında "ekran" değeri (kurucu da aynısını kullanır).

Yalnız paketlenmiş uygulamada (ekran.exe) anlamlıdır; geliştirme ortamında `available()` False.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

log = logging.getLogger(__name__)

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE = "ekran"


def available() -> bool:
    return sys.platform == "win32" and bool(getattr(sys, "frozen", False))


def command(exe: Path | None = None) -> str:
    return f'"{exe or Path(sys.executable)}"'


def is_enabled(key: str = RUN_KEY) -> bool:
    if sys.platform != "win32":
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            value, _ = winreg.QueryValueEx(k, VALUE)
            return bool(str(value).strip())
    except OSError:
        return False


def set_enabled(on: bool, exe: Path | None = None, key: str = RUN_KEY) -> None:
    """Aç/kapat. Hata olursa OSError (ör. kayıt defteri politikası)."""
    if sys.platform != "win32":
        return
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
        if on:
            winreg.SetValueEx(k, VALUE, 0, winreg.REG_SZ, command(exe))
        else:
            try:
                winreg.DeleteValue(k, VALUE)
            except FileNotFoundError:
                pass
    log.info("Windows açılınca başlat: %s", "açık" if on else "kapalı")
