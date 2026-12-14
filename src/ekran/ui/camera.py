"""Kayıtta köşede kamera görüntüsü: FFmpeg'den kare okuyan besleyici ve yuvarlak, taşınabilir balon.

Balon bilerek kayıttan dışlanmaz (ekranın parçası olarak videoya girsin diye). Sürükleyerek taşınır,
fare tekerleğiyle büyür / küçülür, çift tıklayınca köşeler arasında gezer.
"""

from __future__ import annotations

import logging
import subprocess
import threading

from PySide6.QtCore import QObject, QPoint, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from ekran import camera
from ekran.i18n import t

log = logging.getLogger(__name__)

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
CORNERS = ("br", "bl", "tl", "tr")


class CameraFeed(QObject):
    """FFmpeg alt sürecinden ham RGB kareler okur; `frame(QImage)` ana iş parçacığında gelir."""

    frame = Signal(QImage)
    failed = Signal(str)

    def __init__(self, command: list[str], size: int = camera.FRAME):
        super().__init__()
        self.command = command
        self.size = size
        self.proc: subprocess.Popen | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    @property
    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def start(self) -> None:
        if self.proc:
            return
        self._stop.clear()
        try:
            self.proc = subprocess.Popen(
                self.command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, creationflags=_NO_WINDOW,
            )
        except OSError as e:
            self.failed.emit(str(e))
            return
        self._thread = threading.Thread(target=self._read, args=(self.proc,), daemon=True)
        self._thread.start()

    def _read(self, proc: subprocess.Popen) -> None:
        n = self.size * self.size * 3
        got = 0
        while not self._stop.is_set():
            data = proc.stdout.read(n)
            if len(data) < n:
                break
            got += 1
            img = QImage(data, self.size, self.size, self.size * 3, QImage.Format_RGB888).copy()
            self.frame.emit(img)
        if not self._stop.is_set():
            err = proc.stderr.read().decode("utf-8", "replace").strip()[-300:]
            if got == 0:
                self.failed.emit(err or t("Kamera açılamadı.", "Couldn't open the camera."))
            else:
                log.info("Kamera akışı bitti: %s", err)

    def stop(self) -> None:
        self._stop.set()
        proc, self.proc = self.proc, None
        if proc:
            proc.kill()
            try:
                proc.wait(3)
            except subprocess.TimeoutExpired:
                log.warning("Kamera süreci kapanmadı")
            for f in (proc.stdout, proc.stderr):
                if f:
                    f.close()
        if self._thread:
            self._thread.join(2)
            self._thread = None


class CameraBubble(QWidget):
    """Yuvarlak kamera penceresi; ekran kaydına girer."""

    def __init__(self, diameter: int = camera.SIZES["medium"]):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setCursor(Qt.SizeAllCursor)
        self.setToolTip(t("Sürükle: taşı · tekerlek: boyut · çift tık: köşe değiştir",
                          "Drag: move · wheel: size · double-click: change corner"))
        self.image: QImage | None = None
        self.area = QRect()
        self.corner = "br"
        self._drag: QPoint | None = None
        self.set_diameter(diameter)

    def set_diameter(self, d: int) -> None:
        d = max(100, min(480, d))
        center = self.geometry().center() if self.isVisible() else None
        self.setFixedSize(d, d)
        if center is not None:
            self.move(center - QPoint(d // 2, d // 2))

    def set_image(self, img: QImage) -> None:
        self.image = img
        self.update()

    def place(self, area: QRect, corner: str | None = None, margin: int = 24) -> None:
        """Kaydedilen alanın köşesine koy."""
        self.area = QRect(area)
        if corner:
            self.corner = corner
        w, h = self.width(), self.height()
        x = area.right() - w - margin if "r" in self.corner else area.left() + margin
        y = area.bottom() - h - margin if "b" in self.corner else area.top() + margin
        self.move(x, y)

    # --- etkileşim ------------------------------------------------------

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        self._drag = None

    def mouseDoubleClickEvent(self, e):
        i = CORNERS.index(self.corner) if self.corner in CORNERS else 0
        self.place(self.area, CORNERS[(i + 1) % len(CORNERS)])

    def wheelEvent(self, e):
        self.set_diameter(self.width() + (20 if e.angleDelta().y() > 0 else -20))

    # --- çizim -----------------------------------------------------------

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        clip = QPainterPath()
        clip.addEllipse(r)
        p.setClipPath(clip)
        if self.image is not None:
            p.drawImage(r, self.image)
        else:
            p.fillRect(r, QColor(20, 22, 26))
            p.setPen(QColor(200, 200, 200))
            p.drawText(r, Qt.AlignCenter, t("Kamera\naçılıyor…", "Camera\nstarting…"))
        p.setClipping(False)
        p.setPen(QPen(QColor(255, 255, 255, 230), 3))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(r)
        p.end()


class CameraOverlay(QObject):
    """Besleyici ve balonu birlikte yönetir. Kayıt başlarken `start`, bitince `stop`."""

    failed = Signal(str)

    def __init__(self):
        super().__init__()
        self.feed: CameraFeed | None = None
        self.bubble: CameraBubble | None = None

    @property
    def active(self) -> bool:
        return self.feed is not None

    def start(self, command: list[str], area: QRect, diameter: int) -> None:
        self.stop()
        self.bubble = CameraBubble(diameter)
        self.bubble.place(area)
        self.bubble.show()
        self.bubble.raise_()  # öbür "üstte" pencerelerin arkasında kalmasın
        feed = self.feed = CameraFeed(command)
        feed.frame.connect(self.bubble.set_image, Qt.QueuedConnection)
        feed.failed.connect(self._on_failed, Qt.QueuedConnection)
        feed.start()

    def _on_failed(self, message: str) -> None:
        log.warning("Kamera: %s", message)
        self.stop()
        self.failed.emit(message)

    def stop(self) -> None:
        if self.feed:
            self.feed.stop()
            self.feed = None
        if self.bubble:
            self.bubble.close()
            self.bubble.deleteLater()
            self.bubble = None
