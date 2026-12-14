"""Pencere seçici: ekran kararır, imlecin altındaki pencere aydınlanır; tıklanan pencere kaydedilir.

Kayıt, pencerenin o anki dikdörtgeninin alan kaydıdır (pencere kayıt sırasında taşınırsa alan
yerinde kalır; kırmızı çerçeve sınırı gösterir). Seçilen pencere öne getirilir.
Pencere bir monitörden taşıyorsa, merkezinin olduğu monitörle kırpılır.

Koordinatlar: Win32 (DWMWA_EXTENDED_FRAME_BOUNDS) fiziksel piksel verir; Qt (DPI farkında)
mantıksal piksel kullanır. Her ekranın sol üst köşesi iki sistemde aynıdır.
"""

from __future__ import annotations

import logging
import os
import sys
from dataclasses import dataclass

from PySide6.QtCore import QObject, QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QPainter, QPen, QRegion
from PySide6.QtWidgets import QWidget

from ekran.i18n import t
from ekran.recorder import Region
from ekran.ui import theme

log = logging.getLogger(__name__)

MIN_SIZE = 32  # fiziksel piksel
SHADE = QColor(0, 0, 0, 120)
# Masaüstü, görev çubuğu ve kabuk katmanları seçilmesin
SKIP_CLASSES = {
    "Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
    "Windows.UI.Core.CoreWindow", "NotifyIconOverflowWindow", "TopLevelWindowForOverflowXamlIsland",
}


@dataclass(frozen=True)
class WindowInfo:
    hwnd: int
    title: str
    rect: Region  # fiziksel piksel, sanal masaüstü


def window_at(windows: list[WindowInfo], x: int, y: int) -> WindowInfo | None:
    """Z sırasına göre (üstteki önce) noktayı içeren ilk pencere."""
    for w in windows:
        r = w.rect
        if r.x <= x < r.x + r.width and r.y <= y < r.y + r.height:
            return w
    return None


def intersect(a: Region, b: Region) -> Region | None:
    x1, y1 = max(a.x, b.x), max(a.y, b.y)
    x2 = min(a.x + a.width, b.x + b.width)
    y2 = min(a.y + a.height, b.y + b.height)
    if x2 <= x1 or y2 <= y1:
        return None
    return Region(x1, y1, x2 - x1, y2 - y1)


def clip_to_monitor(rect: Region, monitors: list[Region]) -> Region | None:
    """Pencereyi, merkezinin bulunduğu (yoksa en çok örtüştüğü) monitörle kırp."""
    cx, cy = rect.x + rect.width // 2, rect.y + rect.height // 2
    for m in monitors:
        if m.x <= cx < m.x + m.width and m.y <= cy < m.y + m.height:
            return intersect(rect, m)
    best = max(
        (i for m in monitors if (i := intersect(rect, m))),
        key=lambda r: r.width * r.height, default=None,
    )
    return best


def list_windows(exclude_pid: int | None = None) -> list[WindowInfo]:
    """Görünür üst düzey pencereler, üstten alta. Windows dışında boş liste."""
    if sys.platform != "win32":
        return []
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    dwm = ctypes.windll.dwmapi
    exclude_pid = os.getpid() if exclude_pid is None else exclude_pid
    GWL_EXSTYLE, WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE = -20, 0x80, 0x08000000
    DWMWA_EXTENDED_FRAME_BOUNDS, DWMWA_CLOAKED = 9, 14
    user32.GetWindowLongW.restype = ctypes.c_long
    found: list[WindowInfo] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        try:
            if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                return True
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == exclude_pid:
                return True
            cloaked = wintypes.DWORD()
            if dwm.DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, ctypes.byref(cloaked), 4) == 0 \
                    and cloaked.value:
                return True  # başka sanal masaüstünde ya da gizli UWP
            ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            if ex & WS_EX_TOOLWINDOW or ex & WS_EX_NOACTIVATE:
                return True
            cls = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, cls, 256)
            if cls.value in SKIP_CLASSES:
                return True
            n = user32.GetWindowTextLengthW(hwnd)
            if n == 0:
                return True
            title = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, title, n + 1)
            rect = wintypes.RECT()
            # Gölgesiz gerçek sınır; olmazsa GetWindowRect
            if dwm.DwmGetWindowAttribute(hwnd, DWMWA_EXTENDED_FRAME_BOUNDS,
                                         ctypes.byref(rect), ctypes.sizeof(rect)) != 0:
                user32.GetWindowRect(hwnd, ctypes.byref(rect))
            w, h = rect.right - rect.left, rect.bottom - rect.top
            if w >= MIN_SIZE and h >= MIN_SIZE:
                found.append(WindowInfo(int(hwnd), title.value, Region(rect.left, rect.top, w, h)))
        except Exception:
            log.debug("Pencere okunamadı", exc_info=True)
        return True

    user32.EnumWindows(each, 0)
    return found


def bring_to_front(hwnd: int) -> None:
    if sys.platform != "win32":
        return
    import ctypes

    try:
        ctypes.windll.user32.SetForegroundWindow(hwnd)
    except OSError:
        pass


def screen_regions() -> list[tuple[object, Region]]:
    """Qt ekranları ve fiziksel piksel dikdörtgenleri."""
    out = []
    for s in QGuiApplication.screens():
        g, dpr = s.geometry(), s.devicePixelRatio()
        out.append((s, Region(g.x(), g.y(), round(g.width() * dpr), round(g.height() * dpr))))
    return out


def to_local(rect: Region, screen_geom: QRect, dpr: float) -> QRect:
    """Fiziksel dikdörtgen → ekran içi mantıksal dikdörtgen."""
    return QRect(
        round((rect.x - screen_geom.x()) / dpr), round((rect.y - screen_geom.y()) / dpr),
        round(rect.width / dpr), round(rect.height / dpr),
    )


class WindowShade(QWidget):
    """Tek monitörü kaplayan karartma; vurgulanan pencereyi aydınlık bırakır."""

    moved = Signal(QPoint)    # fiziksel nokta
    clicked = Signal()
    cancelled = Signal()

    def __init__(self, screen):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.screen_ = screen
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setGeometry(screen.geometry())
        self.hover: WindowInfo | None = None

    @property
    def dpr(self) -> float:
        return self.screen_.devicePixelRatio()

    def to_physical(self, p: QPoint) -> QPoint:
        g = self.screen_.geometry()
        return QPoint(g.x() + round(p.x() * self.dpr), g.y() + round(p.y() * self.dpr))

    def set_hover(self, win: WindowInfo | None) -> None:
        if win != self.hover:
            self.hover = win
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        full = QRegion(self.rect())
        local = to_local(self.hover.rect, self.screen_.geometry(), self.dpr) if self.hover else QRect()
        visible = local.intersected(self.rect())
        p.setClipRegion(full.subtracted(QRegion(visible)) if visible.isValid() else full)
        p.fillRect(self.rect(), SHADE)
        p.setClipping(False)
        p.setFont(theme.font(9.5, bold=True))
        if visible.isValid():
            p.setPen(QPen(QColor(theme.ACCENT), 3))
            p.setBrush(Qt.NoBrush)
            p.drawRect(visible.adjusted(1, 1, -2, -2))
            title = self.hover.title if len(self.hover.title) <= 60 else self.hover.title[:57] + "…"
            r = self.hover.rect
            self._label(p, f"{title}   ·   {r.width} × {r.height}", visible.topLeft() + QPoint(8, 8))
        else:
            text = t("Kaydedilecek pencereye tıkla   ·   Boş yer: tüm ekran   ·   Esc: iptal",
                     "Click the window to record   ·   Empty area: full screen   ·   Esc: cancel")
            fm = p.fontMetrics()
            self._label(p, text, QPoint((self.width() - fm.horizontalAdvance(text)) // 2 - 14, 40))
        p.end()

    def _label(self, p: QPainter, text: str, pos: QPoint) -> None:
        fm = p.fontMetrics()
        box = QRect(pos, fm.size(0, text)).adjusted(0, 0, 28, 12)
        box.moveLeft(max(4, min(box.left(), self.width() - box.width() - 4)))
        box.moveTop(max(4, min(box.top(), self.height() - box.height() - 4)))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.SURFACE))
        p.drawRoundedRect(box, 8, 8)
        p.setPen(QColor(theme.TEXT))
        p.drawText(box, Qt.AlignCenter, text)

    def showEvent(self, e):
        super().showEvent(e)
        self.activateWindow()
        self.raise_()
        self.setFocus()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.cancelled.emit()
        else:
            super().keyPressEvent(e)

    def mouseMoveEvent(self, e):
        self.moved.emit(self.to_physical(e.position().toPoint()))

    def mousePressEvent(self, e):
        if e.button() == Qt.RightButton:
            self.cancelled.emit()
        elif e.button() == Qt.LeftButton:
            self.moved.emit(self.to_physical(e.position().toPoint()))
            self.clicked.emit()


class WindowSelector(QObject):
    """Tüm monitörlerde karartma; seçilince `selected(Region, QRect)` (RegionSelector ile aynı)."""

    selected = Signal(object, QRect)  # Region (fiziksel), QRect (sanal masaüstü, mantıksal)
    cancelled = Signal()

    def __init__(self, lister=list_windows):
        super().__init__()
        self._lister = lister
        self.shades: list[WindowShade] = []
        self.windows: list[WindowInfo] = []
        self.hover: WindowInfo | None = None
        self._last_point = QPoint()
        self.active = False

    def open(self) -> None:
        if self.active:
            return
        self.active = True
        self.windows = self._lister()  # karartmalar açılmadan önce: onlar listeye girmesin
        cursor_screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        for screen in QGuiApplication.screens():
            shade = WindowShade(screen)
            shade.moved.connect(self._on_moved)
            shade.clicked.connect(self._on_clicked)
            shade.cancelled.connect(self.cancel)
            self.shades.append(shade)
            shade.show()
        for shade in self.shades:
            if shade.screen_ is cursor_screen:
                shade.activateWindow()
                shade.setFocus()
        log.info("Pencere seçimi açıldı (%d pencere)", len(self.windows))

    def _on_moved(self, p: QPoint) -> None:
        self._last_point = p
        self.hover = window_at(self.windows, p.x(), p.y())
        for s in self.shades:
            s.set_hover(self.hover)

    def _on_clicked(self) -> None:
        screens = screen_regions()
        win = self.hover
        if win is not None:
            region = clip_to_monitor(win.rect, [r for _, r in screens])
        else:  # boş yer: o ekranın tamamı
            p = self._last_point
            region = next((r for _, r in screens
                           if r.x <= p.x() < r.x + r.width and r.y <= p.y() < r.y + r.height), None)
        if region is None or region.width < MIN_SIZE or region.height < MIN_SIZE:
            return
        screen = next((s for s, r in screens if intersect(region, r) == region), None)
        if screen is None:
            return
        g, dpr = screen.geometry(), screen.devicePixelRatio()
        logical = to_local(region, g, dpr).translated(g.topLeft())
        log.info("Pencere seçildi: %r %s", win.title if win else "(tüm ekran)", region)
        self._close_all()
        if win is not None:
            bring_to_front(win.hwnd)
        self.selected.emit(region, logical)

    def _close_all(self) -> None:
        for s in self.shades:
            s.close()
        self.shades.clear()
        self.active = False

    def cancel(self) -> None:
        if not self.active:
            return
        log.info("Pencere seçimi iptal")
        self._close_all()
        self.cancelled.emit()
