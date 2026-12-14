"""Ortak görünüm: renkler, stil sayfası, simgeler ve yüzen kart pencereleri.

Görsel dil Windows 11'e yakın: koyu yüzey, yuvarlak köşeler, yumuşak gölge, Segoe UI.
Simgeler dosya gerektirmesin diye QPainter ile çizilir.
"""

from __future__ import annotations

import logging
import sys

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap, QRegion
from PySide6.QtWidgets import QFrame, QGraphicsDropShadowEffect, QVBoxLayout, QWidget

log = logging.getLogger(__name__)

# Renkler
SURFACE = "#202124"
SURFACE_HOVER = "#2c2d31"
BORDER = "#3a3b40"
TEXT = "#f1f1f3"
TEXT_DIM = "#a4a6ad"
ACCENT = "#4c8dff"
ACCENT_HOVER = "#6aa0ff"
RECORD = "#ff4d4f"
SUCCESS = "#3ecf8e"

FONT_FAMILY = "Segoe UI"
SHADOW_MARGIN = 16  # gölge için kartın çevresindeki saydam boşluk

STYLE = f"""
* {{ font-family: "{FONT_FAMILY}"; color: {TEXT}; }}
QFrame#card {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QLabel#title {{ font-size: 10.5pt; font-weight: 600; }}
QLabel#dim {{ color: {TEXT_DIM}; font-size: 9pt; }}
QLabel#timer {{ font-size: 11pt; font-weight: 600; }}
QPushButton {{
    background: {SURFACE_HOVER};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 9pt;
}}
QPushButton:hover {{ background: #36373c; }}
QPushButton:pressed {{ background: #2a2b2f; }}
QPushButton#primary {{ background: {ACCENT}; border-color: {ACCENT}; color: white; }}
QPushButton#primary:hover {{ background: {ACCENT_HOVER}; }}
QPushButton#stop {{
    background: {RECORD}; border-color: {RECORD}; color: white;
    border-radius: 15px; padding: 0 14px; font-weight: 600;
    min-height: 30px; max-height: 30px;
}}
QPushButton#stop:hover {{ background: #ff6b6d; }}
QPushButton#stop:disabled {{ background: #4a3335; border-color: #4a3335; color: {TEXT_DIM}; }}
QPushButton#pause {{
    background: {SURFACE_HOVER}; border: 1px solid #4a4b50; border-radius: 15px;
    min-width: 30px; max-width: 30px; min-height: 30px; max-height: 30px; padding: 0;
}}
QPushButton#pause:hover {{ background: #3a3b40; }}
QPushButton#pause:checked {{ background: #2d4a7a; border-color: {ACCENT}; }}
QFrame#micChip {{
    background: #3d2426;
    border: 1px solid {RECORD};
    border-radius: 11px;
}}
QLabel#micText {{ color: #ffc2c3; font-size: 8.5pt; font-weight: 600; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px 0 2px 2px; }}
QScrollBar::handle:vertical {{ background: #4a4b50; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #5c5e64; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QPushButton#flat {{
    background: transparent; border: none; padding: 3px 6px; color: {TEXT_DIM}; font-size: 8.5pt;
}}
QPushButton#flat:hover {{ color: {TEXT}; background: {SURFACE_HOVER}; }}
QPushButton#flat:disabled {{ color: #6b6d73; }}
QPushButton#close {{
    background: transparent; border: none; padding: 2px; color: {TEXT_DIM};
    font-size: 11pt;
}}
QPushButton#close:hover {{ color: {TEXT}; }}
QDialog#settings, QDialog#about {{ background: {SURFACE}; }}
QLabel#link {{ font-size: 9.5pt; }}

QLabel#section {{ color: {TEXT_DIM}; font-size: 8.5pt; font-weight: 600; letter-spacing: 0.5px; }}
QLabel#error {{ color: #ff8a8b; font-size: 9pt; }}
QLineEdit, QComboBox {{
    background: #17181a;
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 9.5pt;
    selection-background-color: {ACCENT};
}}
QLineEdit:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QLineEdit[readOnly="true"] {{ color: {TEXT_DIM}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView {{
    background: {SURFACE}; border: 1px solid {BORDER}; selection-background-color: {SURFACE_HOVER};
    outline: none; padding: 4px;
}}
QPushButton#segment {{ border-radius: 0; padding: 7px 18px; background: #17181a; }}
QPushButton#segment:checked {{ background: {ACCENT}; border-color: {ACCENT}; color: white; }}
QPushButton#segmentLeft {{
    border-top-right-radius: 0; border-bottom-right-radius: 0;
    padding: 7px 18px; background: #17181a;
}}
QPushButton#segmentRight {{
    border-top-left-radius: 0; border-bottom-left-radius: 0;
    padding: 7px 18px; background: #17181a;
}}
QPushButton#segmentLeft:checked, QPushButton#segmentRight:checked {{
    background: {ACCENT}; border-color: {ACCENT}; color: white;
}}
QPushButton#hotkey {{
    background: #17181a; border-radius: 8px; padding: 6px 12px; min-width: 150px;
    font-size: 9.5pt; font-weight: 600; text-align: left;
}}
QPushButton#hotkey:checked {{ border-color: {ACCENT}; color: {ACCENT_HOVER}; }}
QTabWidget::pane {{ border: none; border-top: 1px solid {BORDER}; }}
QTabBar::tab {{
    background: transparent; color: {TEXT_DIM}; padding: 7px 14px; margin-right: 4px;
    border: none; border-bottom: 2px solid transparent; font-size: 9.5pt;
}}
QTabBar::tab:selected {{ color: {TEXT}; border-bottom-color: {ACCENT}; font-weight: 600; }}
QTabBar::tab:hover {{ color: {TEXT}; }}
QCheckBox {{ font-size: 9.5pt; spacing: 8px; }}
QCheckBox:disabled, QLineEdit:disabled {{ color: {TEXT_DIM}; }}
QCheckBox::indicator {{
    width: 16px; height: 16px; border-radius: 4px;
    border: 1px solid {BORDER}; background: #17181a;
}}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
QMenu {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 10px;
    padding: 6px;
}}
QMenu::item {{ padding: 7px 28px 7px 12px; border-radius: 6px; font-size: 9.5pt; }}
QMenu::item:selected {{ background: {SURFACE_HOVER}; }}
QMenu::item:disabled {{ color: {TEXT_DIM}; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 5px 8px; }}
"""


def checkbox_style() -> str:
    """İşaretli kutuya onay imi. Stil sayfası resmi dosyadan ister; çizip geçici klasöre yazılır."""
    import tempfile
    from pathlib import Path

    path = Path(tempfile.gettempdir()) / "ekran-check.png"
    if not path.is_file():
        try:
            glyph("check", "white", 16).pixmap(16, 16).save(str(path))
        except OSError:
            return ""
    return f'QCheckBox::indicator:checked {{ image: url("{path.as_posix()}"); }}'


def font(size: float = 9.0, bold: bool = False) -> QFont:
    f = QFont(FONT_FAMILY)
    f.setPointSizeF(size)
    f.setBold(bold)
    return f


# --- simgeler ------------------------------------------------------------


def _pixmap(size: int) -> tuple[QPixmap, QPainter]:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    return pm, p


def tray_icon(recording: bool) -> QIcon:
    """Boşta: koyu daire içinde kırmızı nokta. Kayıtta: kırmızı daire içinde beyaz kare."""
    icon = QIcon()
    for size in (16, 20, 24, 32, 48, 64):
        pm, p = _pixmap(size)
        r = QRectF(0.5, 0.5, size - 1, size - 1)
        if recording:
            p.setBrush(QColor(RECORD))
            p.setPen(Qt.NoPen)
            p.drawEllipse(r)
            s = size * 0.36
            p.setBrush(QColor("white"))
            p.drawRoundedRect(QRectF((size - s) / 2, (size - s) / 2, s, s), s * 0.2, s * 0.2)
        else:
            p.setBrush(QColor("#2b2c30"))
            p.setPen(QPen(QColor("#d9dae0"), max(1.0, size / 16)))
            p.drawEllipse(r.adjusted(size * 0.04, size * 0.04, -size * 0.04, -size * 0.04))
            d = size * 0.42
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(RECORD))
            p.drawEllipse(QRectF((size - d) / 2, (size - d) / 2, d, d))
        p.end()
        icon.addPixmap(pm)
    return icon


def glyph(kind: str, color: str = TEXT, size: int = 16) -> QIcon:
    """Düğme simgeleri: folder, copy, check, stop, record, play."""
    pm, p = _pixmap(size)
    c = QColor(color)
    pen = QPen(c, max(1.4, size / 11), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    s = float(size)
    if kind == "folder":
        p.setPen(pen)
        path = QPainterPath()
        path.moveTo(s * 0.12, s * 0.30)
        path.lineTo(s * 0.40, s * 0.30)
        path.lineTo(s * 0.48, s * 0.40)
        path.lineTo(s * 0.88, s * 0.40)
        path.lineTo(s * 0.88, s * 0.80)
        path.lineTo(s * 0.12, s * 0.80)
        path.closeSubpath()
        p.drawPath(path)
    elif kind == "copy":
        p.setPen(pen)
        p.drawRoundedRect(QRectF(s * 0.32, s * 0.30, s * 0.52, s * 0.56), s * 0.08, s * 0.08)
        p.drawPolyline([QPointF(s * 0.20, s * 0.68), QPointF(s * 0.16, s * 0.68),
                        QPointF(s * 0.16, s * 0.14), QPointF(s * 0.62, s * 0.14),
                        QPointF(s * 0.62, s * 0.20)])
    elif kind == "check":
        p.setPen(QPen(c, max(1.8, size / 8), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolyline([QPointF(s * 0.22, s * 0.52), QPointF(s * 0.42, s * 0.72),
                        QPointF(s * 0.80, s * 0.30)])
    elif kind == "stop":
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawRoundedRect(QRectF(s * 0.25, s * 0.25, s * 0.5, s * 0.5), s * 0.1, s * 0.1)
    elif kind == "record":
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawEllipse(QRectF(s * 0.2, s * 0.2, s * 0.6, s * 0.6))
    elif kind == "mic":
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawRoundedRect(QRectF(s * 0.36, s * 0.10, s * 0.28, s * 0.48), s * 0.14, s * 0.14)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(s * 0.24, s * 0.26, s * 0.52, s * 0.44), 180 * 16, 180 * 16)
        p.drawLine(QPointF(s * 0.5, s * 0.70), QPointF(s * 0.5, s * 0.86))
        p.drawLine(QPointF(s * 0.34, s * 0.88), QPointF(s * 0.66, s * 0.88))
    elif kind == "speaker":
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        path = QPainterPath()
        path.moveTo(s * 0.12, s * 0.38)
        path.lineTo(s * 0.30, s * 0.38)
        path.lineTo(s * 0.52, s * 0.18)
        path.lineTo(s * 0.52, s * 0.82)
        path.lineTo(s * 0.30, s * 0.62)
        path.lineTo(s * 0.12, s * 0.62)
        path.closeSubpath()
        p.drawPath(path)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(s * 0.46, s * 0.30, s * 0.24, s * 0.40), -60 * 16, 120 * 16)
        p.drawArc(QRectF(s * 0.46, s * 0.16, s * 0.40, s * 0.68), -60 * 16, 120 * 16)
    elif kind == "mute":
        p.setPen(pen)
        p.drawLine(QPointF(s * 0.2, s * 0.2), QPointF(s * 0.8, s * 0.8))
    elif kind == "region":
        p.setPen(QPen(c, max(1.4, size / 11), Qt.DashLine, Qt.FlatCap, Qt.MiterJoin))
        p.drawRect(QRectF(s * 0.14, s * 0.22, s * 0.72, s * 0.56))
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        for x, y in ((0.14, 0.22), (0.86, 0.22), (0.14, 0.78), (0.86, 0.78)):
            p.drawEllipse(QPointF(s * x, s * y), s * 0.08, s * 0.08)
    elif kind == "window":
        # başlık çubuklu pencere
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(s * 0.12, s * 0.2, s * 0.76, s * 0.6), s * 0.08, s * 0.08)
        p.drawLine(QPointF(s * 0.12, s * 0.36), QPointF(s * 0.88, s * 0.36))
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        for x in (0.2, 0.28):
            p.drawEllipse(QPointF(s * x, s * 0.28), s * 0.03, s * 0.03)
    elif kind == "gif":
        # film karesi: çerçeve + iki yanda delikler
        p.setPen(pen)
        p.drawRoundedRect(QRectF(s * 0.14, s * 0.20, s * 0.72, s * 0.60), s * 0.08, s * 0.08)
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        for y in (0.32, 0.50, 0.68):
            p.drawRect(QRectF(s * 0.20, s * (y - 0.04), s * 0.08, s * 0.08))
            p.drawRect(QRectF(s * 0.72, s * (y - 0.04), s * 0.08, s * 0.08))
        path = QPainterPath()
        path.moveTo(s * 0.42, s * 0.36)
        path.lineTo(s * 0.62, s * 0.50)
        path.lineTo(s * 0.42, s * 0.64)
        path.closeSubpath()
        p.drawPath(path)
    elif kind == "trim":
        # makas: iki halka + çapraz bıçaklar
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        r = s * 0.13
        p.drawEllipse(QPointF(s * 0.28, s * 0.72), r, r)
        p.drawEllipse(QPointF(s * 0.72, s * 0.72), r, r)
        p.drawLine(QPointF(s * 0.36, s * 0.62), QPointF(s * 0.74, s * 0.16))
        p.drawLine(QPointF(s * 0.64, s * 0.62), QPointF(s * 0.26, s * 0.16))
    elif kind == "rename":
        # kalem + altında çizgi
        p.setPen(pen)
        path = QPainterPath()
        path.moveTo(s * 0.24, s * 0.70)
        path.lineTo(s * 0.28, s * 0.54)
        path.lineTo(s * 0.62, s * 0.20)
        path.lineTo(s * 0.76, s * 0.34)
        path.lineTo(s * 0.42, s * 0.68)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(s * 0.54, s * 0.28), QPointF(s * 0.68, s * 0.42))
        p.drawLine(QPointF(s * 0.20, s * 0.84), QPointF(s * 0.80, s * 0.84))
    elif kind == "blur":
        # büyükten küçüğe nokta ızgarası (bulanık/pikselli görünüm)
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        for i, x in enumerate((0.22, 0.5, 0.78)):
            for j, y in enumerate((0.22, 0.5, 0.78)):
                r = (0.11, 0.08, 0.05)[max(i, j) if (i + j) % 2 == 0 else min(2, i + j)] * s
                p.drawEllipse(QPointF(s * x, s * y), r, r)
    elif kind == "guide":
        # adım listesi: solda noktalar, sağda satırlar
        p.setPen(pen)
        for y in (0.26, 0.50, 0.74):
            p.drawLine(QPointF(s * 0.42, s * y), QPointF(s * 0.86, s * y))
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        for y in (0.26, 0.50, 0.74):
            p.drawEllipse(QPointF(s * 0.20, s * y), s * 0.08, s * 0.08)
    elif kind == "send":
        # kağıt uçak
        p.setPen(pen)
        path = QPainterPath()
        path.moveTo(s * 0.12, s * 0.46)
        path.lineTo(s * 0.88, s * 0.14)
        path.lineTo(s * 0.62, s * 0.86)
        path.lineTo(s * 0.46, s * 0.56)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(s * 0.46, s * 0.56), QPointF(s * 0.88, s * 0.14))
    elif kind == "settings":
        # üç kaydırıcı
        p.setPen(pen)
        for y, knob in ((0.25, 0.65), (0.5, 0.35), (0.75, 0.55)):
            p.drawLine(QPointF(s * 0.12, s * y), QPointF(s * 0.88, s * y))
            p.setBrush(QColor(SURFACE))
            p.drawEllipse(QPointF(s * knob, s * y), s * 0.1, s * 0.1)
    elif kind == "info":
        # daire içinde "i"
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(s * 0.5, s * 0.5), s * 0.38, s * 0.38)
        p.drawLine(QPointF(s * 0.5, s * 0.46), QPointF(s * 0.5, s * 0.70))
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawEllipse(QPointF(s * 0.5, s * 0.32), s * 0.06, s * 0.06)
    elif kind == "shot":
        # fotoğraf makinesi
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(s * 0.12, s * 0.30, s * 0.76, s * 0.50), s * 0.08, s * 0.08)
        p.drawLine(QPointF(s * 0.36, s * 0.30), QPointF(s * 0.42, s * 0.20))
        p.drawLine(QPointF(s * 0.42, s * 0.20), QPointF(s * 0.58, s * 0.20))
        p.drawLine(QPointF(s * 0.58, s * 0.20), QPointF(s * 0.64, s * 0.30))
        p.drawEllipse(QPointF(s * 0.50, s * 0.55), s * 0.14, s * 0.14)
    elif kind == "pause":
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        for x in (0.28, 0.56):
            p.drawRoundedRect(QRectF(s * x, s * 0.22, s * 0.16, s * 0.56), s * 0.04, s * 0.04)
    elif kind == "play":
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        path = QPainterPath()
        path.moveTo(s * 0.30, s * 0.20)
        path.lineTo(s * 0.80, s * 0.50)
        path.lineTo(s * 0.30, s * 0.80)
        path.closeSubpath()
        p.drawPath(path)
    p.end()
    return QIcon(pm)


# --- yüzen kart pencere --------------------------------------------------


def style_menu(menu) -> None:
    """Menüye yuvarlak köşeli koyu görünüm ver."""
    menu.setWindowFlags(menu.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
    menu.setAttribute(Qt.WA_TranslucentBackground)
    menu.setStyleSheet(STYLE)


def dark_title_bar(widget: QWidget) -> None:
    """Windows 10 20H1+ / 11: pencere başlık çubuğunu koyu yap (olmazsa sessizce geç)."""
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes

    hwnd = wintypes.HWND(int(widget.winId()))
    on = ctypes.c_int(1)
    for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (eski derlemelerde 19)
        try:
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, attr, ctypes.byref(on), ctypes.sizeof(on)
            ) == 0:
                return
        except OSError:
            return


def exclude_from_capture(widget: QWidget) -> bool:
    """Pencereyi ekran kayıtlarından hariç tut (Windows 10 2004+). Başarılıysa True."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes

    WDA_EXCLUDEFROMCAPTURE = 0x11
    hwnd = wintypes.HWND(int(widget.winId()))
    ok = bool(ctypes.windll.user32.SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE))
    if not ok:
        log.warning("SetWindowDisplayAffinity başarısız; pencere kayda girebilir")
    return ok


class FloatingCard(QWidget):
    """Çerçevesiz, her zaman üstte, odağı çalmayan yuvarlak kart.

    İçerik `self.card` üzerine kurulur. `draggable=True` ise sürüklenebilir.

    `translucent=True`: yarı saydam pencere + yumuşak gölge (en güzel görünüm).
    `translucent=False`: saydamlıksız pencere, köşeler maskeyle kesilir, gölge yok.
    Kayıttan hariç tutulacak pencereler için gerekir: Windows yarı saydam (layered)
    pencerelerde SetWindowDisplayAffinity'yi her makinede kabul etmiyor.
    """

    RADIUS = 12

    def __init__(self, draggable: bool = False, translucent: bool = True):
        super().__init__(
            None,
            Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint
            | Qt.NoDropShadowWindowHint,
        )
        self.translucent = translucent
        self.margin = SHADOW_MARGIN if translucent else 0
        if translucent:
            self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setStyleSheet(STYLE)
        self._draggable = draggable
        self._drag_from: QPoint | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(self.margin, self.margin, self.margin, self.margin)
        self.card = QFrame(self)
        self.card.setObjectName("card")
        if translucent:
            shadow = QGraphicsDropShadowEffect(self.card)
            shadow.setBlurRadius(28)
            shadow.setOffset(0, 6)
            shadow.setColor(QColor(0, 0, 0, 150))
            self.card.setGraphicsEffect(shadow)
        outer.addWidget(self.card)

    def resizeEvent(self, e):
        if not self.translucent:
            path = QPainterPath()
            path.addRoundedRect(QRectF(self.rect()), self.RADIUS, self.RADIUS)
            self.setMask(QRegion(path.toFillPolygon().toPolygon()))
        super().resizeEvent(e)

    def place_top_center(self, screen_geom, margin: int = 10) -> None:
        self.adjustSize()
        x = screen_geom.x() + (screen_geom.width() - self.width()) // 2
        self.move(x, screen_geom.y() + margin - self.margin // 2)

    def place_bottom_right(self, screen_geom, margin: int = 12) -> None:
        self.adjustSize()
        self.move(
            screen_geom.right() - self.width() - margin + self.margin,
            screen_geom.bottom() - self.height() - margin + self.margin,
        )

    # sürükleme
    def mousePressEvent(self, e):
        if self._draggable and e.button() == Qt.LeftButton:
            self._drag_from = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag_from is not None:
            self.move(e.globalPosition().toPoint() - self._drag_from)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._drag_from = None
        super().mouseReleaseEvent(e)
