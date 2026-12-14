"""Sistem genelinde kısayol (Windows RegisterHotKey).

Kısayol gizli bir pencereye kaydedilir; WM_HOTKEY o pencerenin nativeEvent'ine gelir.
Uygulama arka plandayken (tepside) de çalışır.
"""

from __future__ import annotations

import logging
import sys

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget

from ekran.i18n import t

log = logging.getLogger(__name__)

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000  # tuş basılı tutulunca tekrar tetiklenmesin
WM_HOTKEY = 0x0312

_MODS = {
    "ctrl": MOD_CONTROL, "control": MOD_CONTROL,
    "shift": MOD_SHIFT,
    "alt": MOD_ALT,
    "win": MOD_WIN, "meta": MOD_WIN,
}


def parse_hotkey(text: str, allow_bare: bool = False) -> tuple[int, int]:
    """'Ctrl+Shift+R' → (değiştiriciler, sanal tuş kodu).

    `allow_bare`: değiştiricisiz tuşa izin ver (yalnız geçici kısayollar için, ör. çizim kipinde Esc).
    """
    parts = [p.strip().lower() for p in text.split("+") if p.strip()]
    if not parts:
        raise ValueError(t("Kısayol boş.", "Shortcut is empty."))
    *mod_names, key = parts
    mods = 0
    for name in mod_names:
        if name not in _MODS:
            raise ValueError(t(f"Bilinmeyen değiştirici: {name}", f"Unknown modifier: {name}"))
        mods |= _MODS[name]
    if not mods and not allow_bare:
        raise ValueError(t("Kısayolda en az bir değiştirici (Ctrl, Shift, Alt, Win) olmalı.",
                           "Shortcut needs at least one modifier (Ctrl, Shift, Alt, Win)."))
    if key in ("esc", "escape"):
        vk = 0x1B  # VK_ESCAPE
    elif len(key) == 1 and key.isascii() and key.isalnum():
        vk = ord(key.upper())
    elif key.startswith("f") and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
        vk = 0x70 + int(key[1:]) - 1  # VK_F1 = 0x70
    else:
        raise ValueError(t(f"Desteklenmeyen tuş: {key}", f"Unsupported key: {key}"))
    return mods, vk


class GlobalHotkey(QWidget):
    """Gizli pencere; kısayola basılınca `activated` yayar."""

    activated = Signal()

    def __init__(self, text: str, hotkey_id: int = 1, allow_bare: bool = False):
        super().__init__()
        self.text = text
        self._id = hotkey_id
        self.mods, self.vk = parse_hotkey(text, allow_bare)
        self.registered = False

    def set_text(self, text: str) -> bool:
        """Kısayolu değiştir; kayıtlıysa yenisiyle yeniden kaydet. Kayıt sonucu döner."""
        mods, vk = parse_hotkey(text)  # geçersizse ValueError, eskisi kalır
        was = self.registered
        self.unregister()
        self.text, self.mods, self.vk = text, mods, vk
        return self.register() if was else True

    def register(self) -> bool:
        if sys.platform != "win32":
            return False
        import ctypes
        from ctypes import wintypes

        hwnd = wintypes.HWND(int(self.winId()))  # gizli yerel pencereyi oluşturur
        ok = ctypes.windll.user32.RegisterHotKey(hwnd, self._id, self.mods | MOD_NOREPEAT, self.vk)
        self.registered = bool(ok)
        return self.registered

    def unregister(self) -> None:
        if self.registered and sys.platform == "win32":
            import ctypes
            from ctypes import wintypes

            ctypes.windll.user32.UnregisterHotKey(wintypes.HWND(int(self.winId())), self._id)
            self.registered = False

    def nativeEvent(self, event_type, message):
        if sys.platform == "win32":
            from ctypes import wintypes

            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and msg.wParam == self._id:
                log.info("Kısayol: %s", self.text)
                self.activated.emit()
                return True, 0
        return super().nativeEvent(event_type, message)
