"""Alan seçme katmanı ve kayıt sırasında alanın çevresindeki çerçeve.

Her monitöre ayrı, ekranı karartan bir pencere açılır. Fareyle sürüklenen dikdörtgen
aydınlık kalır; bırakınca alan seçilir. Tek tıklama o monitörün tamamını seçer.
Esc ya da sağ tık iptal eder.

Koordinatlar: Qt mantıksal piksel kullanır, FFmpeg fiziksel piksel ister. Qt'de bir ekranın
sol üst köşesi fiziksel konumuyla aynıdır; ekran içindeki uzaklıklar ölçek katsayısıyla çarpılır.
"""

from __future__ import annotations

import logging

from PySide6.QtCore import QObject, QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QPainter, QPen, QRegion
from PySide6.QtWidgets import QWidget

from ekran.i18n import t
from ekran.recorder import Region
from ekran.ui import theme

log = logging.getLogger(__name__)

CLICK_TOLERANCE = 5   # bu kadar mantıksal pikselden az sürükleme tıklama sayılır
MIN_SIZE = 16         # fiziksel piksel; daha küçük alanlar kabul edilmez
SHADE = QColor(0, 0, 0, 120)


def to_physical(local: QRect, screen_geom: QRect, dpr: float) -> Region:
    """Ekran içi mantıksal dikdörtgen → sanal masaüstünde fiziksel piksel alanı."""
    return Region(
        screen_geom.x() + round(local.x() * dpr),
        screen_geom.y() + round(local.y() * dpr),
        round(local.width() * dpr),
        round(local.height() * dpr),
    )


class ScreenShade(QWidget):
    """Tek monitörü kaplayan karartma; seçimi çizer."""

    selected = Signal(QRect)   # ekran içi mantıksal dikdörtgen
    cancelled = Signal()

    def __init__(self, screen):
        super().__init__(
            None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.screen_ = screen
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setCursor(Qt.CrossCursor)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setGeometry(screen.geometry())
        self._origin: QPoint | None = None
        self._rect = QRect()
        self._mouse = QPoint(-1, -1)

    @property
    def dpr(self) -> float:
        return self.screen_.devicePixelRatio()

    def selection(self) -> QRect:
        return QRect(self._rect)

    # --- çizim -----------------------------------------------------------

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        full = QRegion(self.rect())
        r = self._rect.normalized()
        p.setClipRegion(full.subtracted(QRegion(r)) if r.isValid() else full)
        p.fillRect(self.rect(), SHADE)
        p.setClipping(False)
        p.setFont(theme.font(9.5, bold=True))

        if r.isValid():
            p.setPen(QPen(QColor(theme.ACCENT), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRect(r.adjusted(-1, -1, 0, 0))
            w, h = round(r.width() * self.dpr), round(r.height() * self.dpr)
            self._label(p, f"{w} × {h}", r.bottomLeft() + QPoint(0, 8), below=True)
        else:
            text = t("Kaydedilecek alanı sürükleyerek seç   ·   Tıkla: tüm ekran   ·   Esc: iptal",
                     "Drag to select the area to record   ·   Click: full screen   ·   Esc: cancel")
            fm = p.fontMetrics()
            pos = QPoint((self.width() - fm.horizontalAdvance(text)) // 2 - 14, 40)
            self._label(p, text, pos, below=True)
            if self.rect().contains(self._mouse):
                # artı imlecin yanında ince kılavuz çizgiler
                p.setPen(QPen(QColor(255, 255, 255, 70), 1, Qt.DashLine))
                p.drawLine(0, self._mouse.y(), self.width(), self._mouse.y())
                p.drawLine(self._mouse.x(), 0, self._mouse.x(), self.height())
        p.end()

    def _label(self, p: QPainter, text: str, pos: QPoint, below: bool) -> None:
        fm = p.fontMetrics()
        box = QRect(pos, fm.size(0, text)).adjusted(0, 0, 28, 12)
        # ekranın dışına taşmasın
        if box.bottom() > self.height() - 4:
            box.moveBottom(self.height() - 4)
        box.moveLeft(max(4, min(box.left(), self.width() - box.width() - 4)))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.SURFACE))
        p.drawRoundedRect(box, 8, 8)
        p.setPen(QColor(theme.TEXT))
        p.drawText(box, Qt.AlignCenter, text)

    # --- fare ve klavye --------------------------------------------------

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

    def mousePressEvent(self, e):
        if e.button() == Qt.RightButton:
            self.cancelled.emit()
        elif e.button() == Qt.LeftButton:
            self._origin = e.position().toPoint()
            self._rect = QRect()
            self.update()

    def mouseMoveEvent(self, e):
        pos = e.position().toPoint()
        self._mouse = pos
        if self._origin is not None:
            pos.setX(max(0, min(pos.x(), self.width())))
            pos.setY(max(0, min(pos.y(), self.height())))
            if (pos - self._origin).manhattanLength() >= CLICK_TOLERANCE:
                # QRect(nokta, nokta) köşeleri dahil sayar (+1); genişlik = gerçek fark olsun
                o = self._origin
                self._rect = QRect(
                    min(o.x(), pos.x()), min(o.y(), pos.y()),
                    abs(pos.x() - o.x()), abs(pos.y() - o.y()),
                )
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton or self._origin is None:
            return
        self._origin = None
        r = self._rect
        if not r.isValid():
            self.selected.emit(self.rect())  # tıklama: tüm ekran
        elif r.width() * self.dpr >= MIN_SIZE and r.height() * self.dpr >= MIN_SIZE:
            self.selected.emit(QRect(r))
        else:
            self._rect = QRect()  # çok küçük: yeniden seçsin
            self.update()


class RegionSelector(QObject):
    """Tüm monitörlerde karartma açar; seçim ya da iptal olunca hepsini kapatır."""

    selected = Signal(object, QRect)  # Region (fiziksel), QRect (sanal masaüstü, mantıksal)
    cancelled = Signal()

    def __init__(self):
        super().__init__()
        self.shades: list[ScreenShade] = []
        self.active = False

    def open(self) -> None:
        if self.active:
            return
        self.active = True
        cursor_screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        for screen in QGuiApplication.screens():
            shade = ScreenShade(screen)
            shade.selected.connect(lambda r, s=shade: self._on_selected(s, r))
            shade.cancelled.connect(self.cancel)
            self.shades.append(shade)
            shade.show()
        # klavye odağı imlecin olduğu ekranda olsun (Esc çalışsın)
        for shade in self.shades:
            if shade.screen_ is cursor_screen:
                shade.activateWindow()
                shade.setFocus()
        log.info("Alan seçimi açıldı (%d ekran)", len(self.shades))

    def _close_all(self) -> None:
        for shade in self.shades:
            shade.close()
        self.shades.clear()
        self.active = False

    def cancel(self) -> None:
        if not self.active:
            return
        log.info("Alan seçimi iptal")
        self._close_all()
        self.cancelled.emit()

    def _on_selected(self, shade: ScreenShade, local: QRect) -> None:
        geom = shade.screen_.geometry()
        region = to_physical(local, geom, shade.dpr)
        logical = local.translated(geom.topLeft())
        log.info("Alan seçildi: %s", region)
        self._close_all()
        self.selected.emit(region, logical)


class RegionFrame(QWidget):
    """Kayıt sırasında alanın hemen DIŞINA çizilen kırmızı çerçeve.

    Çerçeve alanın dışında kaldığı için videoya girmez; tıklamalar içinden geçer.
    """

    THICKNESS = 3

    def __init__(self):
        super().__init__(
            None,
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
            | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setStyleSheet(f"background: {theme.RECORD};")

    def show_around(self, rect: QRect) -> None:
        t = self.THICKNESS
        outer = rect.adjusted(-t, -t, t, t)
        self.setGeometry(outer)
        ring = QRegion(0, 0, outer.width(), outer.height()).subtracted(
            QRegion(t, t, rect.width(), rect.height())
        )
        self.setMask(ring)
        self.show()
