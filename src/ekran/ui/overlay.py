"""Kayıt çubuğu: kayıt sürerken ekranın üstünde duran küçük, sürüklenebilir hap.

[● yanıp sönen nokta] Kaydediliyor 00:12  [■ Durdur]

Ekran kayıtlarından hariç tutulur; videoda görünmez.
"""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ekran.ui import theme


def format_elapsed(seconds: float) -> str:
    s = int(seconds)
    h, rem = divmod(s, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


class PulseDot(QWidget):
    """Kayıtta yanıp sönen kırmızı nokta; hazırlanırken gri."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(14, 14)
        self.active = False
        self._phase = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(60)

    def _tick(self):
        self._phase = (self._phase + 1) % 34
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        if self.active:
            # 0..1..0 arası yumuşak nabız
            t = abs(self._phase - 17) / 17
            halo = QColor(theme.RECORD)
            halo.setAlphaF(0.15 + 0.25 * (1 - t))
            p.setBrush(halo)
            p.drawEllipse(QRectF(0, 0, 14, 14))
            p.setBrush(QColor(theme.RECORD))
        else:
            p.setBrush(QColor(theme.TEXT_DIM))
        p.drawEllipse(QRectF(3, 3, 8, 8))
        p.end()


class RecordingBar(theme.FloatingCard):
    stop_clicked = Signal()

    def __init__(self, hotkey_text: str = ""):
        # Saydamlıksız: ancak böyle kayıttan hariç tutulabiliyor (theme.FloatingCard)
        super().__init__(draggable=True, translucent=False)
        row = QHBoxLayout(self.card)
        row.setContentsMargins(14, 8, 8, 8)
        row.setSpacing(10)

        self.dot = PulseDot()
        row.addWidget(self.dot)

        texts = QVBoxLayout()
        texts.setSpacing(0)
        self.status = QLabel("Hazırlanıyor…")
        self.status.setObjectName("dim")
        self.timer = QLabel("00:00")
        self.timer.setObjectName("timer")
        texts.addWidget(self.status)
        texts.addWidget(self.timer)
        row.addLayout(texts)
        row.addSpacing(4)

        # Ses göstergeleri: mikrofon açıkken belirgin kırmızı etiket, sistem sesi için simge
        self.speaker = QLabel()
        self.speaker.setPixmap(theme.glyph("speaker", theme.TEXT_DIM, 16).pixmap(16, 16))
        self.speaker.setToolTip("Sistem sesi kaydediliyor")
        self.speaker.hide()
        row.addWidget(self.speaker)
        self.mic_chip = QFrame()
        self.mic_chip.setObjectName("micChip")
        self.mic_chip.setToolTip("Mikrofon açık: sesin de kaydediliyor")
        chip = QHBoxLayout(self.mic_chip)
        chip.setContentsMargins(6, 2, 9, 2)
        chip.setSpacing(4)
        mic_icon = QLabel()
        mic_icon.setPixmap(theme.glyph("mic", "#ffc2c3", 14).pixmap(14, 14))
        mic_text = QLabel("Mikrofon")
        mic_text.setObjectName("micText")
        chip.addWidget(mic_icon)
        chip.addWidget(mic_text)
        self.mic_chip.hide()
        row.addWidget(self.mic_chip)
        row.addSpacing(2)

        self.stop_btn = QPushButton(" Durdur")
        self.stop_btn.setObjectName("stop")
        self.stop_btn.setIcon(theme.glyph("stop", "white", 14))
        self.stop_btn.setIconSize(QSize(12, 12))
        self.stop_btn.setCursor(Qt.PointingHandCursor)
        self.stop_btn.setToolTip(f"Kaydı durdur ({hotkey_text})" if hotkey_text else "Kaydı durdur")
        self.stop_btn.clicked.connect(self.stop_clicked)
        row.addWidget(self.stop_btn)

        self.setCursor(Qt.SizeAllCursor)
        self.stop_btn.setCursor(Qt.PointingHandCursor)
        theme.exclude_from_capture(self)

    def set_audio(self, system: bool, mic: bool) -> None:
        self.speaker.setVisible(system)
        self.mic_chip.setVisible(mic)
        self.adjustSize()

    def set_starting(self):
        self.dot.active = False
        self.status.setText("Hazırlanıyor…")
        self.timer.setText("00:00")
        self.stop_btn.setEnabled(False)

    def set_recording(self, elapsed: float = 0.0):
        self.dot.active = True
        self.status.setText("Kaydediliyor")
        self.timer.setText(format_elapsed(elapsed))
        self.stop_btn.setEnabled(True)

    def set_saving(self):
        self.dot.active = False
        self.status.setText("Kaydediliyor…")
        self.timer.setText("Dosya yazılıyor")
        self.stop_btn.setEnabled(False)
