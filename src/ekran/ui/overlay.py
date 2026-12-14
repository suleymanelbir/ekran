"""Kayıt çubuğu: kayıt sürerken ekranın üstünde duran küçük, sürüklenebilir hap.

[● yanıp sönen nokta] Kaydediliyor 00:12  [■ Durdur]

Ekran kayıtlarından hariç tutulur; videoda görünmez.
"""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ekran.i18n import t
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


class LevelMeter(QWidget):
    """Mikrofon seviyesi: -60…0 dBFS arası dolan küçük çubuk (yeşil → sarı → kırmızı)."""

    FLOOR = -60.0

    def __init__(self):
        super().__init__()
        self.setFixedSize(34, 6)
        self.level = 0.0   # 0..1
        self.muted = False

    def set_db(self, db: float | None) -> None:
        if db is None:
            target = 0.0
        else:
            target = max(0.0, min(1.0, (db - self.FLOOR) / -self.FLOOR))
        # hızlı yüksel, yavaş düş (gösterge titremesin)
        self.level = target if target > self.level else self.level * 0.7 + target * 0.3
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 40))
        r = QRectF(self.rect())
        p.drawRoundedRect(r, 3, 3)
        if self.level > 0.01:
            color = QColor(theme.TEXT_DIM) if self.muted else QColor(
                theme.SUCCESS if self.level < 0.7 else ("#f5c542" if self.level < 0.9 else theme.RECORD))
            p.setBrush(color)
            p.drawRoundedRect(QRectF(0, 0, r.width() * self.level, r.height()), 3, 3)
        p.end()


class MicChip(QFrame):
    """Mikrofon açık etiketi: canlı seviye; tıklayınca sessize al / aç."""

    toggled = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("micChip")
        self.setCursor(Qt.PointingHandCursor)
        row = QHBoxLayout(self)
        row.setContentsMargins(6, 2, 9, 2)
        row.setSpacing(5)
        self.icon = QLabel()
        self.text = QLabel(t("Mikrofon", "Microphone"))
        self.text.setObjectName("micText")
        self.meter = LevelMeter()
        row.addWidget(self.icon)
        row.addWidget(self.text)
        row.addWidget(self.meter)
        self.muted = False
        self.set_muted(False)

    def set_muted(self, muted: bool) -> None:
        self.muted = muted
        self.meter.muted = muted
        self.icon.setPixmap(theme.glyph("mute" if muted else "mic", "#a4a6ad" if muted else "#ffc2c3",
                                        14).pixmap(14, 14))
        self.text.setText(t("Sessiz", "Muted") if muted else t("Mikrofon", "Microphone"))
        self.setProperty("muted", muted)
        self.setStyleSheet(
            "QFrame#micChip { background: #2a2b2f; border: 1px solid #4a4b50; border-radius: 11px; }"
            "QLabel#micText { color: #a4a6ad; }" if muted else ""
        )
        self.setToolTip(t("Mikrofon sessizde: tıkla, aç", "Microphone muted. Click to unmute") if muted
                        else t("Mikrofon açık: sesin de kaydediliyor. Tıkla, sessize al",
                               "Microphone on: your voice is being recorded. Click to mute"))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.toggled.emit()
            e.accept()
        else:
            super().mousePressEvent(e)


class RecordingBar(theme.FloatingCard):
    stop_clicked = Signal()
    mic_toggled = Signal()
    pause_clicked = Signal()
    draw_clicked = Signal()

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
        self.status = QLabel(t("Hazırlanıyor…", "Preparing…"))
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
        self.speaker.setToolTip(t("Sistem sesi kaydediliyor", "Recording system audio"))
        self.speaker.hide()
        row.addWidget(self.speaker)
        self.mic_chip = MicChip()
        self.mic_chip.toggled.connect(self.mic_toggled)
        self.mic_chip.hide()
        row.addWidget(self.mic_chip)
        row.addSpacing(2)

        self.pause_btn = QPushButton()
        self.pause_btn.setObjectName("pause")
        self.pause_btn.setCheckable(True)
        self.pause_btn.setIconSize(QSize(14, 14))
        self.pause_btn.setCursor(Qt.PointingHandCursor)
        self.pause_btn.clicked.connect(lambda: self.pause_clicked.emit())
        row.addWidget(self.pause_btn)
        self._set_pause_look(False)

        self.draw_btn = QPushButton()
        self.draw_btn.setObjectName("pause")
        self.draw_btn.setCheckable(True)
        self.draw_btn.setIcon(theme.glyph("rename", "white", 14))
        self.draw_btn.setIconSize(QSize(14, 14))
        self.draw_btn.setToolTip(t("Ekrana çiz (kalem, ok, kutu)", "Draw on screen (pen, arrow, box)"))
        self.draw_btn.clicked.connect(lambda: self.draw_clicked.emit())
        row.addWidget(self.draw_btn)

        self.stop_btn = QPushButton(t(" Durdur", " Stop"))
        self.stop_btn.setObjectName("stop")
        self.stop_btn.setIcon(theme.glyph("stop", "white", 14))
        self.stop_btn.setIconSize(QSize(12, 12))
        self.stop_btn.setCursor(Qt.PointingHandCursor)
        self.stop_btn.setToolTip(t(f"Kaydı durdur ({hotkey_text})", f"Stop recording ({hotkey_text})") if hotkey_text
                                    else t("Kaydı durdur", "Stop recording"))
        self.stop_btn.clicked.connect(self.stop_clicked)
        row.addWidget(self.stop_btn)

        self.setCursor(Qt.SizeAllCursor)
        self.stop_btn.setCursor(Qt.PointingHandCursor)
        self.pause_btn.setCursor(Qt.PointingHandCursor)
        self.draw_btn.setCursor(Qt.PointingHandCursor)
        theme.exclude_from_capture(self)

    def set_audio(self, system: bool, mic: bool) -> None:
        self.speaker.setVisible(system)
        self.mic_chip.setVisible(mic)
        self.mic_chip.set_muted(False)
        self.mic_chip.meter.set_db(None)
        self.adjustSize()

    def set_mic_level(self, db: float | None) -> None:
        self.mic_chip.meter.set_db(db)

    def set_mic_muted(self, muted: bool) -> None:
        self.mic_chip.set_muted(muted)
        self.adjustSize()

    def _set_pause_look(self, paused: bool) -> None:
        self.pause_btn.setChecked(paused)
        self.pause_btn.setIcon(theme.glyph("play" if paused else "pause", "white", 14))
        self.pause_btn.setToolTip(t("Kaydı sürdür", "Resume recording") if paused else t("Kaydı duraklat", "Pause recording"))

    def set_paused(self, elapsed: float) -> None:
        self.dot.active = False
        self.status.setText(t("Duraklatıldı", "Paused"))
        self.timer.setText(format_elapsed(elapsed))
        self._set_pause_look(True)
        self.pause_btn.setEnabled(True)
        self.stop_btn.setEnabled(True)
        self.draw_btn.setEnabled(True)
        self.mic_chip.meter.set_db(None)

    def set_transition(self, text: str, paused_look: bool) -> None:
        """Duraklatılıyor / sürdürülüyor: düğmeler kısa süre kapalı."""
        self.dot.active = False
        self.status.setText(text)
        self._set_pause_look(paused_look)
        self.pause_btn.setEnabled(False)
        self.stop_btn.setEnabled(False)

    def set_starting(self):
        self.dot.active = False
        self.status.setText(t("Hazırlanıyor…", "Preparing…"))
        self.timer.setText("00:00")
        self.stop_btn.setEnabled(False)
        self.pause_btn.setEnabled(False)
        self.draw_btn.setEnabled(False)
        self.draw_btn.setChecked(False)
        self._set_pause_look(False)

    def set_recording(self, elapsed: float = 0.0):
        self.dot.active = True
        self.status.setText(t("Kaydediliyor", "Recording"))
        self.timer.setText(format_elapsed(elapsed))
        self.stop_btn.setEnabled(True)
        self.draw_btn.setEnabled(True)
        if self.pause_btn.isChecked() or not self.pause_btn.isEnabled():
            self._set_pause_look(False)
            self.pause_btn.setEnabled(True)

    def set_saving(self):
        self.dot.active = False
        self.status.setText(t("Kaydediliyor…", "Saving…"))
        self.timer.setText(t("Dosya yazılıyor", "Writing file"))
        self.stop_btn.setEnabled(False)
        self.pause_btn.setEnabled(False)
        self.draw_btn.setEnabled(False)
