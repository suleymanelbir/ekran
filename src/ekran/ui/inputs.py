"""Tuş ve tıklama gösterimi: kayıt sırasında basılan kısayolları ve fare tıklamalarını ekranda gösterir.

Bu pencereler videoya GİRER (kayıt çubuğunun tersine). Windows düşük düzey kancaları
(WH_KEYBOARD_LL / WH_MOUSE_LL) ana iş parçacığına kurulur; Qt'nin olay döngüsü mesajları
pompaladığı için ayrı bir döngü gerekmez. Kanca işlevi hızlı dönmeli: yalnız kuyruklu sinyal yayar.

Gizlilik: varsayılan "shortcuts" kipi yalnız Ctrl/Alt/Win birleşimlerini ve özel tuşları gösterir;
düz yazılan harfler (ör. parola) gösterilmez. "all" kipi her tuşu gösterir.
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable

from PySide6.QtCore import (
    QEasingCurve,
    QObject,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ekran.i18n import t
from ekran.steps import StepLog
from ekran.ui import theme

log = logging.getLogger(__name__)


# Sanal tuş kodları
VK_SHIFT, VK_CONTROL, VK_MENU = 0x10, 0x11, 0x12
VK_LSHIFT, VK_RSHIFT, VK_LCONTROL, VK_RCONTROL, VK_LMENU, VK_RMENU = 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5
VK_LWIN, VK_RWIN = 0x5B, 0x5C
MODIFIER_VKS = {
    VK_SHIFT: "Shift", VK_LSHIFT: "Shift", VK_RSHIFT: "Shift",
    VK_CONTROL: "Ctrl", VK_LCONTROL: "Ctrl", VK_RCONTROL: "Ctrl",
    VK_MENU: "Alt", VK_LMENU: "Alt",
    # Sağ Alt Türkçe klavyede AltGr'dir (@, €, {…); Windows ayrıca sahte bir sol Ctrl basar.
    VK_RMENU: "AltGr",
    VK_LWIN: "Win", VK_RWIN: "Win",
}
MOD_ORDER = ("Ctrl", "Alt", "Shift", "Win")

# Yalnız kısayollar kipinde de gösterilen tuşlar (yazı içeriği sızdırmaz)
SPECIAL_KEYS = {
    0x08: "⌫", 0x09: "Tab", 0x0D: "Enter", 0x1B: "Esc", 0x20: t("Boşluk", "Space"),
    0x21: "PgUp", 0x22: "PgDn", 0x23: "End", 0x24: "Home",
    0x25: "←", 0x26: "↑", 0x27: "→", 0x28: "↓",
    0x2C: "PrtSc", 0x2D: "Ins", 0x2E: "Del",
    **{0x70 + i: f"F{i + 1}" for i in range(24)},
}
# Boşluk yalnız kısayollar kipinde tek başına gösterilmez (yazarken çok sık)
TYPING_SPECIALS = {0x20, 0x08}


def key_name(vk: int, char: Callable[[int], str | None] | None = None) -> str | None:
    """Tuşun ekranda görünecek adı. `char`: klavye düzenine göre karakter (ör. Ğ)."""
    if vk in SPECIAL_KEYS:
        return SPECIAL_KEYS[vk]
    if 0x30 <= vk <= 0x39 or 0x41 <= vk <= 0x5A:
        if char and (c := char(vk)):
            return c.upper()
        return chr(vk)
    if 0x60 <= vk <= 0x69:
        return f"Num {vk - 0x60}"
    if char and (c := char(vk)) and c.isprintable() and not c.isspace():
        return c.upper()
    return None


def describe(vk: int, mods: set[str], mode: str,
             char: Callable[[int], str | None] | None = None) -> str | None:
    """Tuş basışını metne çevir; gösterilmeyecekse None.

    >>> describe(0x43, {"Ctrl"}, "shortcuts")
    'Ctrl + C'
    """
    if mode == "off" or vk in MODIFIER_VKS:
        return None
    name = key_name(vk, char)
    if name is None:
        return None
    if "AltGr" in mods:
        # AltGr ile yazılan karakter (ör. @ parolada) kısayol değil; sahte Ctrl'yi de yok say
        mods = mods - {"AltGr", "Ctrl"}
    strong = mods & {"Ctrl", "Alt", "Win"}
    # Yalnız kısayollar: Shift+harf ya da düz harf yazıdır, gösterilmez.
    # Özel tuşlar (Enter, Esc, oklar…) tek başına da gösterilir.
    typing = vk not in SPECIAL_KEYS or vk in TYPING_SPECIALS
    if mode == "shortcuts" and not strong and typing:
        return None
    ordered = [m for m in MOD_ORDER if m in mods]
    return " + ".join([*ordered, name])


# --- Windows kancaları -------------------------------------------------------


class InputHooks(QObject):
    """Klavye ve fare kancaları. `key(metin)`, `click(fiziksel x, y, düğme)` yayar."""

    key = Signal(str)
    click = Signal(int, int, str)   # "left" | "right" | "middle"

    def __init__(self, key_mode: str = "shortcuts", clicks: bool = True):
        super().__init__()
        self.key_mode = key_mode
        self.clicks = clicks
        self._mods: set[str] = set()
        self._hooks: list[int] = []
        self._procs = []  # ctypes geri çağırmaları çöp toplanmasın

    @property
    def active(self) -> bool:
        return bool(self._hooks)

    def install(self) -> bool:
        if sys.platform != "win32" or self._hooks:
            return bool(self._hooks)
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        LRESULT = ctypes.c_ssize_t
        HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
        user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
        user32.SetWindowsHookExW.restype = wintypes.HHOOK
        user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
        user32.CallNextHookEx.restype = LRESULT
        user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
        kernel32.GetModuleHandleW.restype = wintypes.HMODULE
        self._user32 = user32

        class KBD(ctypes.Structure):
            _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD),
                        ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                        ("extra", ctypes.c_size_t)]

        class MSLL(ctypes.Structure):
            _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG), ("mouseData", wintypes.DWORD),
                        ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                        ("extra", ctypes.c_size_t)]

        WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP = 0x100, 0x101, 0x104, 0x105
        BUTTONS = {0x201: "left", 0x204: "right", 0x207: "middle"}

        def char_of(vk: int) -> str | None:
            # Ön plandaki pencerenin klavye düzeni (Türkçe Q'da Ğ, Ü, Ş… doğru çıksın)
            hwnd = user32.GetForegroundWindow()
            tid = user32.GetWindowThreadProcessId(hwnd, None)
            layout = user32.GetKeyboardLayout(tid)
            code = user32.MapVirtualKeyExW(vk, 2, layout) & 0x7FFFFFFF  # MAPVK_VK_TO_CHAR
            return chr(code) if code else None

        user32.GetKeyboardLayout.restype = wintypes.HKL
        user32.MapVirtualKeyExW.argtypes = [wintypes.UINT, wintypes.UINT, wintypes.HKL]

        @HOOKPROC
        def kbd_proc(code, wparam, lparam):
            if code == 0:
                try:
                    k = ctypes.cast(lparam, ctypes.POINTER(KBD)).contents
                    vk = k.vkCode
                    if wparam in (WM_KEYDOWN, WM_SYSKEYDOWN):
                        if vk in MODIFIER_VKS:
                            self._mods.add(MODIFIER_VKS[vk])
                        elif text := describe(vk, set(self._mods), self.key_mode, char_of):
                            self.key.emit(text)
                    elif wparam in (WM_KEYUP, WM_SYSKEYUP) and vk in MODIFIER_VKS:
                        self._mods.discard(MODIFIER_VKS[vk])
                except Exception:  # kanca asla patlamamalı
                    log.debug("Klavye kancası hatası", exc_info=True)
            return user32.CallNextHookEx(None, code, wparam, lparam)

        @HOOKPROC
        def mouse_proc(code, wparam, lparam):
            if code == 0 and wparam in BUTTONS:
                try:
                    m = ctypes.cast(lparam, ctypes.POINTER(MSLL)).contents
                    self.click.emit(m.x, m.y, BUTTONS[wparam])
                except Exception:
                    log.debug("Fare kancası hatası", exc_info=True)
            return user32.CallNextHookEx(None, code, wparam, lparam)

        module = kernel32.GetModuleHandleW(None)
        wanted = []
        if self.key_mode != "off":
            wanted.append((13, kbd_proc))  # WH_KEYBOARD_LL
        if self.clicks:
            wanted.append((14, mouse_proc))  # WH_MOUSE_LL
        for kind, proc in wanted:
            h = user32.SetWindowsHookExW(kind, proc, module, 0)
            if h:
                self._hooks.append(h)
                self._procs.append(proc)
            else:
                log.warning("Kanca kurulamadı (%d): hata %d", kind, ctypes.get_last_error())
        log.info("Giriş kancaları: %d kuruldu (tuş: %s, tıklama: %s)",
                 len(self._hooks), self.key_mode, self.clicks)
        return bool(self._hooks)

    def uninstall(self) -> None:
        for h in self._hooks:
            self._user32.UnhookWindowsHookEx(h)
        self._hooks.clear()
        self._procs.clear()
        self._mods.clear()


def physical_to_logical(x: int, y: int) -> QPoint:
    """Fiziksel ekran pikseli → Qt mantıksal koordinatı (farklı DPI'lı monitörlerde de)."""
    for s in QGuiApplication.screens():
        g = s.geometry()
        dpr = s.devicePixelRatio()
        if g.x() <= x < g.x() + g.width() * dpr and g.y() <= y < g.y() + g.height() * dpr:
            return QPoint(g.x() + round((x - g.x()) / dpr), g.y() + round((y - g.y()) / dpr))
    return QPoint(x, y)


# --- ekrandaki göstergeler -----------------------------------------------------

_OVERLAY_FLAGS = (
    Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint | Qt.NoDropShadowWindowHint
    | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus
)


class ClickRipple(QWidget):
    """Tıklanan noktada büyüyüp kaybolan halka."""

    SIZE = 84
    COLORS = {"left": theme.ACCENT, "right": "#ff9f43", "middle": theme.SUCCESS}  # noqa: RUF012

    def __init__(self):
        super().__init__(None, _OVERLAY_FLAGS)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(self.SIZE, self.SIZE)
        self.t = 0.0
        self.color = QColor(theme.ACCENT)
        self.anim = QVariantAnimation(self)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.setDuration(650)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.valueChanged.connect(self._step)
        self.anim.finished.connect(self.hide)

    def play(self, center: QPoint, button: str) -> None:
        self.color = QColor(self.COLORS.get(button, theme.ACCENT))
        self.move(center.x() - self.SIZE // 2, center.y() - self.SIZE // 2)
        self.t = 0.0
        self.show()
        self.raise_()
        self.anim.stop()
        self.anim.start()

    def _step(self, v) -> None:
        self.t = float(v)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self.t
        r = 10 + (self.SIZE / 2 - 14) * t
        # ilk yarıda tam görünür, sonra solar (15 kare/sn kayıtta da en az birkaç karede görünsün)
        alpha = 1.0 if t < 0.5 else max(0.0, 1 - (t - 0.5) * 2)
        center = QPointF(self.SIZE / 2, self.SIZE / 2)
        fill = QColor(self.color)
        fill.setAlphaF(0.30 * alpha)
        p.setBrush(fill)
        dark = QColor(0, 0, 0)
        dark.setAlphaF(0.55 * alpha)
        p.setPen(QPen(dark, 6))  # koyu kontur: açık ve kalabalık zeminde de seçilsin
        p.drawEllipse(center, r, r)
        ring = QColor(self.color)
        ring.setAlphaF(alpha)
        p.setPen(QPen(ring, 3.5))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(center, r, r)
        p.end()


class KeyCaption(QWidget):
    """Kayıt alanının alt ortasında basılan kısayolu gösteren hap."""

    HOLD_MS = 1400

    def __init__(self):
        super().__init__(None, _OVERLAY_FLAGS)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.text = ""
        self.count = 1
        self.area = QRect()
        self._font = theme.font(15, bold=True)
        self._hide = QTimer(self)
        self._hide.setSingleShot(True)
        self._hide.timeout.connect(self.hide)

    def show_key(self, text: str, area: QRect) -> None:
        if text == self.text and self.isVisible():
            self.count += 1
        else:
            self.text, self.count = text, 1
        self.area = area
        label = self.label()
        from PySide6.QtGui import QFontMetrics

        fm = QFontMetrics(self._font)
        w = fm.horizontalAdvance(label) + 40
        h = fm.height() + 22
        w = min(w, max(120, area.width() - 20))
        self.setFixedSize(w, h)
        self.move(area.center().x() - w // 2, area.bottom() - h - max(24, area.height() // 12))
        self.show()
        self.raise_()
        self.update()
        self._hide.start(self.HOLD_MS)

    def label(self) -> str:
        return f"{self.text}  ×{self.count}" if self.count > 1 else self.text

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(20, 21, 24, 225))
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setPen(QColor("white"))
        p.setFont(self._font)
        p.drawText(self.rect(), Qt.AlignCenter, self.label())
        p.end()


class InputOverlay(QObject):
    """Kancaları ve göstergeleri birlikte yönetir. Kayıt başlarken `start`, biterken `stop`."""

    def __init__(self):
        super().__init__()
        self.hooks: InputHooks | None = None
        self.caption = KeyCaption()
        self.ripples = [ClickRipple() for _ in range(4)]
        self._next = 0
        self.area = QRect()
        self.steps: StepLog | None = None
        self._show_keys = self._show_clicks = True  # start() kipe göre ayarlar

    def start(self, area: QRect, key_mode: str, clicks: bool, steps: StepLog | None = None) -> bool:
        """Göstergeleri başlat. `steps` verilirse tıklamalar ve kısayollar ona da yazılır
        (gösterim kapalı olsa bile)."""
        self.stop()
        self._show_keys, self._show_clicks, self.steps = key_mode != "off", clicks, steps
        hook_keys = key_mode if key_mode != "off" else ("shortcuts" if steps else "off")
        hook_clicks = clicks or steps is not None
        if hook_keys == "off" and not hook_clicks:
            return False
        self.area = QRect(area)
        hooks = self.hooks = InputHooks(hook_keys, hook_clicks)
        # Kuyruklu: kanca işlevi hemen dönsün, çizim sonra yapılsın
        hooks.key.connect(self.on_key, Qt.QueuedConnection)
        hooks.click.connect(self.on_click, Qt.QueuedConnection)
        return hooks.install()

    def stop(self) -> None:
        if self.hooks:
            self.hooks.uninstall()
            self.hooks = None
        self.steps = None
        self.caption.hide()
        for r in self.ripples:
            r.hide()

    def on_key(self, text: str) -> None:
        if self.steps:
            self.steps.add_key(text)
        if self._show_keys:
            self.caption.show_key(text, self.area)

    def on_click(self, x: int, y: int, button: str) -> None:
        if self.steps:
            self.steps.add_click(x, y, button)
        if not self._show_clicks:
            return
        pos = physical_to_logical(x, y)
        r = self.ripples[self._next]
        self._next = (self._next + 1) % len(self.ripples)
        r.play(pos, button)

    def close(self) -> None:
        self.stop()
        self.caption.close()
        for r in self.ripples:
            r.close()
