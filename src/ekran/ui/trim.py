"""Kırpma penceresi: videonun başını ve sonunu kes.

Zaman çubuğundaki iki tutamaç başlangıç ve bitişi seçer; önizleme, sürüklenen tutamacın
karesini gösterir. Sonuç yeni bir dosyadır (<ad>_kirpik.mp4); istenirse orijinal
Geri Dönüşüm Kutusu'na taşınır.
"""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ekran import convert
from ekran.ffmpeg import FFmpegNotFound
from ekran.i18n import t
from ekran.ui import theme
from ekran.ui.jobs import BackgroundJob

log = logging.getLogger(__name__)

_ERRORS = (convert.ConvertError, FFmpegNotFound, OSError)
STEP = 10  # çubuk birimi: saniyenin 1/10'u


def format_precise(seconds: float) -> str:
    """01:23.4 biçimi (kırpmada onda bir saniye önemli)."""
    seconds = max(0.0, seconds)
    m, s = divmod(seconds, 60)
    return f"{int(m):02d}:{s:04.1f}"


class RangeBar(QWidget):
    """İki tutamaçlı zaman çubuğu. Değerler saniyenin onda biri cinsinden tamsayı."""

    changed = Signal(int)  # sürüklenen tutamaç: 0 başlangıç, 1 bitiş

    HANDLE = 9
    PAD = 12

    def __init__(self, maximum: int, min_gap: int):
        super().__init__()
        self.maximum = max(1, maximum)
        self.min_gap = min(min_gap, self.maximum)
        self.start, self.end = 0, self.maximum
        self._drag: int | None = None
        self.setMinimumHeight(34)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.active = 0

    # koordinat dönüşümü
    def _x(self, v: int) -> float:
        w = self.width() - 2 * self.PAD
        return self.PAD + w * v / self.maximum

    def _v(self, x: float) -> int:
        w = max(1, self.width() - 2 * self.PAD)
        return round(min(max(0.0, (x - self.PAD) / w), 1.0) * self.maximum)

    def set_values(self, start: int, end: int, which: int | None = None) -> None:
        start = max(0, min(start, self.maximum - self.min_gap))
        end = min(self.maximum, max(end, start + self.min_gap))
        if which == 0:  # başlangıç bitişi itemez
            start = min(start, self.end - self.min_gap)
            end = self.end
        elif which == 1:
            end = max(end, self.start + self.min_gap)
            start = self.start
        if (start, end) != (self.start, self.end):
            self.start, self.end = start, end
            self.update()
            self.changed.emit(which if which is not None else 0)

    def move_handle(self, which: int, value: int) -> None:
        self.active = which
        if which == 0:
            self.set_values(value, self.end, 0)
        else:
            self.set_values(self.start, value, 1)

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        v = self._v(e.position().x())
        # en yakın tutamaç; eşitse tıklanan tarafa göre
        self._drag = 0 if abs(v - self.start) < abs(v - self.end) or v < self.start else 1
        self.move_handle(self._drag, v)

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            self.move_handle(self._drag, self._v(e.position().x()))

    def mouseReleaseEvent(self, _e):
        self._drag = None

    def keyPressEvent(self, e):
        step = {Qt.Key_Left: -1, Qt.Key_Right: 1}.get(e.key())
        if step is None:
            super().keyPressEvent(e)
            return
        if e.modifiers() & Qt.ShiftModifier:
            step *= STEP  # Shift: 1 saniye
        cur = self.start if self.active == 0 else self.end
        self.move_handle(self.active, cur + step)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        cy = self.height() / 2
        track = QRectF(self.PAD, cy - 3, self.width() - 2 * self.PAD, 6)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 40))
        p.drawRoundedRect(track, 3, 3)
        sel = QRectF(QPointF(self._x(self.start), cy - 3), QPointF(self._x(self.end), cy + 3))
        p.setBrush(QColor(theme.ACCENT))
        p.drawRect(sel)
        for i, v in enumerate((self.start, self.end)):
            p.setPen(QPen(QColor(theme.ACCENT_HOVER if i == self.active else "#ffffff"), 2))
            p.setBrush(QColor("#1d1e22"))
            p.drawEllipse(QPointF(self._x(v), cy), self.HANDLE, self.HANDLE)
        p.end()

    def handle_pos(self, which: int) -> QPointF:
        """Testler için: tutamacın pencere içindeki yeri."""
        return QPointF(self._x(self.start if which == 0 else self.end), self.height() / 2)


class FrameView(QLabel):
    """Kareyi oranını koruyarak gösterir."""

    def __init__(self):
        super().__init__(t("Kare yükleniyor…", "Loading frame…"))
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(480, 270)
        self.setStyleSheet(f"background: #111214; color: {theme.TEXT_DIM}; border-radius: 8px;")
        self._pm: QPixmap | None = None

    def set_frame(self, pm: QPixmap) -> None:
        self._pm = pm
        self._rescale()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._rescale()

    def _rescale(self) -> None:
        if self._pm and not self._pm.isNull():
            self.setPixmap(self._pm.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))


class TrimDialog(QDialog):
    """Kaydedince `produced(yeni_dosya, süre)` yayar."""

    produced = Signal(object, object)  # Path, float | None

    def __init__(self, path: Path, crf: int = 20, parent: QWidget | None = None):
        super().__init__(parent)
        self.path = Path(path)
        self.crf = crf
        self.setObjectName("settings")
        self.setWindowTitle(t(f"ekran - Kırp: {self.path.name}", f"ekran - Trim: {self.path.name}"))
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setStyleSheet(theme.STYLE + theme.checkbox_style())
        self.info = convert.probe(self.path)
        self.duration = self.info.duration or 0.0
        if self.duration < convert.MIN_TRIM * 2:
            raise convert.ConvertError(t("Video kırpmak için çok kısa.", "The video is too short to trim."))
        self._job: BackgroundJob | None = None
        self._frame_job: BackgroundJob | None = None
        self._frame_wanted: float | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(8)
        title = QLabel(t("Baştan ve sondan kes", "Trim the start and end"))
        title.setFont(theme.font(13, bold=True))
        root.addWidget(title)
        hint = QLabel(t("Tutamaçları sürükle; ←/→ onda bir saniye, Shift ile bir saniye kaydırır. "
                        "Önizlemede sürüklediğin tutamacın karesi görünür.",
                        "Drag the handles; ←/→ move by a tenth of a second, with Shift by one second. "
                        "The preview shows the frame at the handle you are dragging."))
        hint.setObjectName("dim")
        hint.setWordWrap(True)
        root.addWidget(hint)

        self.view = FrameView()
        root.addWidget(self.view, 1)

        self.bar = RangeBar(int(self.duration * STEP), int(convert.MIN_TRIM * STEP))
        self.bar.changed.connect(self._on_range)
        root.addWidget(self.bar)

        trow = QHBoxLayout()
        self.start_label = QLabel()
        self.length_label = QLabel()
        self.length_label.setObjectName("dim")
        self.length_label.setAlignment(Qt.AlignCenter)
        self.end_label = QLabel()
        self.end_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        trow.addWidget(self.start_label)
        trow.addWidget(self.length_label, 1)
        trow.addWidget(self.end_label)
        root.addLayout(trow)

        self.recycle = QCheckBox(t("Kaydettikten sonra orijinali Geri Dönüşüm Kutusu'na taşı",
                                     "Move the original to the Recycle Bin after saving"))
        root.addWidget(self.recycle)

        brow = QHBoxLayout()
        self.status = QLabel("")
        self.status.setObjectName("dim")
        self.status.setWordWrap(True)
        brow.addWidget(self.status, 1)
        self.cancel_btn = QPushButton(t("İptal", "Cancel"))
        self.cancel_btn.clicked.connect(self.reject)
        self.save_btn = QPushButton(t("Kırp ve kaydet", "Trim and save"))
        self.save_btn.setObjectName("primary")
        self.save_btn.clicked.connect(self.save)
        brow.addWidget(self.cancel_btn)
        brow.addWidget(self.save_btn)
        root.addLayout(brow)

        self._seek_timer = QTimer(self)
        self._seek_timer.setSingleShot(True)
        self._seek_timer.setInterval(120)
        self._seek_timer.timeout.connect(self._load_active)

        self.resize(860, 640)
        self._update_labels()
        self._load_frame(0.0)

    def showEvent(self, e):
        super().showEvent(e)
        theme.dark_title_bar(self)
        self.bar.setFocus()

    @property
    def start(self) -> float:
        return self.bar.start / STEP

    @property
    def end(self) -> float:
        # son tutamaç en sondaysa gerçek süreyi kullan (onda bire yuvarlama kırpmasın)
        return self.duration if self.bar.end >= self.bar.maximum else self.bar.end / STEP

    @property
    def whole(self) -> bool:
        return self.bar.start == 0 and self.bar.end >= self.bar.maximum

    def _update_labels(self) -> None:
        self.start_label.setText(t("Başlangıç  ", "Start  ") + format_precise(self.start))
        self.end_label.setText(t("Bitiş  ", "End  ") + format_precise(self.end))
        cut = self.duration - (self.end - self.start)
        self.length_label.setText(
            t(f"Kalan {format_precise(self.end - self.start)} · kesilen {format_precise(cut)}",
              f"Kept {format_precise(self.end - self.start)} · cut {format_precise(cut)}"))
        if self._job is None:
            self.save_btn.setEnabled(not self.whole)
            self.status.setStyleSheet("")
            self.status.setText(t("Başı ya da sonu seç.", "Move the start or end.") if self.whole else "")

    def _on_range(self, _which: int) -> None:
        self._update_labels()
        self._seek_timer.start()

    def _load_active(self) -> None:
        if self.bar.active == 0:
            self._load_frame(self.start)
        else:
            # bitiş karesi: son kareyi göstermek için biraz geriden al
            self._load_frame(max(0.0, self.end - 0.05))

    # --- kare ------------------------------------------------------------

    def _load_frame(self, seconds: float) -> None:
        if self._frame_job is not None:
            self._frame_wanted = seconds
            return
        job = self._frame_job = BackgroundJob(
            lambda _p: convert.extract_frame(self.path, seconds), expected=_ERRORS
        )
        job.done.connect(self._on_frame)
        job.failed.connect(lambda msg: self._on_frame(None, msg))
        job.start()

    def _on_frame(self, data: bytes | None, error: str | None = None) -> None:
        self._frame_job = None
        if data:
            pm = QPixmap()
            pm.loadFromData(data, "PNG")
            self.view.set_frame(pm)
        elif error:
            log.warning("Kare alınamadı: %s", error)
        if self._frame_wanted is not None:
            t, self._frame_wanted = self._frame_wanted, None
            self._load_frame(t)

    # --- kaydet ----------------------------------------------------------

    def save(self) -> None:
        if self._job or self.whole:
            return
        start, end, recycle = self.start, self.end, self.recycle.isChecked()

        def work(progress):
            out = convert.trim_video(self.path, start, end, crf=self.crf, progress=progress)
            note = ""
            if recycle:
                try:
                    convert.move_to_recycle_bin(self.path)
                except OSError as e:
                    note = str(e)
            return out, note, end - start

        job = self._job = BackgroundJob(work, expected=_ERRORS)
        job.progress.connect(lambda pct: self.status.setText(t(f"Kırpılıyor… %{pct}", f"Trimming… {pct}%")))
        job.done.connect(self._on_saved)
        job.failed.connect(self._on_failed)
        for w in (self.bar, self.recycle, self.save_btn):
            w.setEnabled(False)
        self.status.setStyleSheet("")
        self.status.setText(t("Kırpılıyor… %0", "Trimming… 0%"))
        job.start()

    def _on_saved(self, result) -> None:
        out, note, length = result
        self._job = None
        if note:
            log.warning("Orijinal taşınamadı: %s", note)
        self.produced.emit(out, length)
        self.accept()

    def _on_failed(self, message: str) -> None:
        self._job = None
        for w in (self.bar, self.recycle):
            w.setEnabled(True)
        self._update_labels()
        self.status.setStyleSheet("color: #ff8a8b;")
        self.status.setText(t("Olmadı: ", "Failed: ") + message)

    def reject(self) -> None:
        if self._job is not None:
            return  # işlem sürerken kapatma (yarım dosya kalmasın)
        super().reject()
