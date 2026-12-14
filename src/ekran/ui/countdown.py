"""Kayıt öncesi geri sayım: kaydedilecek alanın ortasında büyük 3-2-1.

Tıklamak ya da aynı kısayola yeniden basmak iptal eder. Sayım bitince pencere kapanır ve
`finished` yayılır; kayıt ondan sonra başlar, sayaç videoya girmez.
"""

from __future__ import annotations

from PySide6.QtCore import QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ekran.i18n import t
from ekran.ui import theme

SIZE = 200
TICK_MS = 1000


class CountdownOverlay(QWidget):
    finished = Signal()
    cancelled = Signal()

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint
                         | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(SIZE, SIZE)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(t("Tıkla: iptal", "Click to cancel"))
        self.remaining = 0
        self._timer = QTimer(self)
        self._timer.setInterval(TICK_MS)
        self._timer.timeout.connect(self._tick)

    @property
    def active(self) -> bool:
        return self._timer.isActive()

    def start(self, seconds: int, area: QRect) -> None:
        self.remaining = max(1, seconds)
        self.move(area.center().x() - SIZE // 2, area.center().y() - SIZE // 2)
        self.show()
        self.raise_()
        self.update()
        self._timer.start()

    def cancel(self) -> None:
        if not self.active:
            return
        self._timer.stop()
        self.hide()
        self.cancelled.emit()

    def _tick(self) -> None:
        self.remaining -= 1
        if self.remaining <= 0:
            self._timer.stop()
            self.hide()
            self.finished.emit()
        else:
            self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.cancel()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(8, 8, SIZE - 16, SIZE - 16)
        p.setPen(QPen(QColor(theme.RECORD), 4))
        p.setBrush(QColor(20, 21, 24, 215))
        p.drawEllipse(r)
        p.setPen(QColor("white"))
        f = QFont(theme.font(10))
        f.setPixelSize(92)
        f.setBold(True)
        p.setFont(f)
        p.drawText(r.adjusted(0, -12, 0, -12), Qt.AlignCenter, str(self.remaining))
        f.setPixelSize(13)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor(theme.TEXT_DIM))
        p.drawText(r.adjusted(0, 0, 0, -34), Qt.AlignHCenter | Qt.AlignBottom, t("tıkla: iptal", "click to cancel"))
        p.end()
