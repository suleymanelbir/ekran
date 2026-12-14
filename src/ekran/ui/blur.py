"""Bulanıklaştırma düzenleyicisi: videonun bir karesi üzerinde gizlenecek alanlar seçilir.

Kutular videonun tamamına uygulanır. Sonuç yeni bir dosyadır (<ad>_gizli.mp4); istenirse
orijinal Geri Dönüşüm Kutusu'na taşınır (geri alınabilir).

Kullanım: sürükle → yeni kutu · kutuyu sürükle → taşı · sağ tık ya da Delete → sil.
"""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ekran import convert
from ekran.convert import Box
from ekran.ffmpeg import FFmpegNotFound
from ekran.i18n import t
from ekran.ui import theme
from ekran.ui.jobs import BackgroundJob
from ekran.ui.overlay import format_elapsed

log = logging.getLogger(__name__)

MODE_LABELS = {
    "blur": t("Bulanık", "Blur"),
    "pixel": t("Pikselli", "Pixelate"),
    "black": t("Siyah kutu", "Black box"),
}
_ERRORS = (convert.ConvertError, FFmpegNotFound, OSError)


class BoxCanvas(QWidget):
    """Kareyi gösterir; kutular video pikseli cinsinden tutulur."""

    changed = Signal()

    def __init__(self, video_size: QSize):
        super().__init__()
        self.vsize = video_size
        self.frame: QPixmap | None = None
        self.boxes: list[Box] = []
        self.selected: int | None = None
        self.mode = "blur"
        self._drag_origin: QPointF | None = None   # video koordinatı
        self._draft: Box | None = None
        self._moving: tuple[int, QPointF, Box] | None = None
        self.setMinimumSize(640, 360)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.CrossCursor)

    # --- koordinatlar ----------------------------------------------------

    def view_rect(self) -> QRectF:
        """Karenin pencerede çizildiği alan (en-boy oranı korunur)."""
        vw, vh = self.vsize.width(), self.vsize.height()
        scale = min(self.width() / vw, self.height() / vh)
        w, h = vw * scale, vh * scale
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

    def to_video(self, p: QPointF) -> QPointF:
        r = self.view_rect()
        s = self.vsize.width() / r.width()
        x = (p.x() - r.x()) * s
        y = (p.y() - r.y()) * s
        return QPointF(max(0, min(x, self.vsize.width())), max(0, min(y, self.vsize.height())))

    def to_view(self, b: Box) -> QRectF:
        r = self.view_rect()
        s = r.width() / self.vsize.width()
        return QRectF(r.x() + b.x * s, r.y() + b.y * s, b.width * s, b.height * s)

    def box_at(self, p: QPointF) -> int | None:
        for i in range(len(self.boxes) - 1, -1, -1):
            if self.to_view(self.boxes[i]).contains(p):
                return i
        return None

    # --- düzenleme -------------------------------------------------------

    def set_frame(self, pm: QPixmap) -> None:
        self.frame = pm
        self.update()

    def set_mode(self, mode: str) -> None:
        self.mode = mode
        self.update()

    def clear(self) -> None:
        self.boxes.clear()
        self.selected = None
        self.changed.emit()
        self.update()

    def delete(self, i: int | None) -> None:
        if i is None or not 0 <= i < len(self.boxes):
            return
        del self.boxes[i]
        self.selected = None
        self.changed.emit()
        self.update()

    def mousePressEvent(self, e):
        pos = e.position()
        hit = self.box_at(pos)
        if e.button() == Qt.RightButton:
            self.delete(hit)
            return
        if e.button() != Qt.LeftButton:
            return
        self.setFocus()
        if hit is not None:
            self.selected = hit
            self._moving = (hit, self.to_video(pos), self.boxes[hit])
            self.setCursor(Qt.SizeAllCursor)
        else:
            self.selected = None
            self._drag_origin = self.to_video(pos)
            self._draft = None
        self.update()

    def mouseMoveEvent(self, e):
        pos = e.position()
        if self._moving:
            i, start, orig = self._moving
            now = self.to_video(pos)
            dx, dy = round(now.x() - start.x()), round(now.y() - start.y())
            vw, vh = self.vsize.width(), self.vsize.height()
            x = max(0, min(orig.x + dx, vw - orig.width))
            y = max(0, min(orig.y + dy, vh - orig.height))
            self.boxes[i] = Box(x, y, orig.width, orig.height)
            self.update()
        elif self._drag_origin is not None:
            a, b = self._drag_origin, self.to_video(pos)
            self._draft = Box(round(min(a.x(), b.x())), round(min(a.y(), b.y())),
                              round(abs(b.x() - a.x())), round(abs(b.y() - a.y())))
            self.update()
        else:
            self.setCursor(Qt.SizeAllCursor if self.box_at(pos) is not None else Qt.CrossCursor)

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        if self._moving:
            self._moving = None
            self.changed.emit()
        elif (d := self._draft) is not None and min(d.width, d.height) >= convert.MIN_BOX:
            self.boxes.append(d)
            self.selected = len(self.boxes) - 1
            self.changed.emit()
        self._drag_origin = None
        self._draft = None
        self.setCursor(Qt.CrossCursor)
        self.update()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.delete(self.selected)
        else:
            super().keyPressEvent(e)

    # --- çizim -----------------------------------------------------------

    def _preview(self, p: QPainter, b: Box, target: QRectF) -> None:
        """Etkinin yaklaşık önizlemesi (asıl işlem FFmpeg'de)."""
        if self.mode == "black" or self.frame is None:
            p.fillRect(target, Qt.black)
            return
        fx = self.frame.width() / self.vsize.width()
        src = QRect(round(b.x * fx), round(b.y * fx), max(1, round(b.width * fx)),
                    max(1, round(b.height * fx)))
        piece = self.frame.copy(src)
        if self.mode == "pixel":
            small = piece.scaled(max(1, b.width // 16), max(1, b.height // 16),
                                 Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            p.setRenderHint(QPainter.SmoothPixmapTransform, False)
            p.drawPixmap(target, small, QRectF(small.rect()))
        else:
            small = piece.scaled(max(1, b.width // 24), max(1, b.height // 24),
                                 Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            p.setRenderHint(QPainter.SmoothPixmapTransform, True)
            p.drawPixmap(target, small, QRectF(small.rect()))

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#111214"))
        view = self.view_rect()
        if self.frame:
            p.setRenderHint(QPainter.SmoothPixmapTransform, True)
            p.drawPixmap(view, self.frame, QRectF(self.frame.rect()))
        else:
            p.setPen(QColor(theme.TEXT_DIM))
            p.drawText(self.rect(), Qt.AlignCenter, t("Kare yükleniyor…", "Loading frame…"))
        for i, b in enumerate(self.boxes):
            target = self.to_view(b)
            self._preview(p, b, target)
            color = QColor(theme.ACCENT if i == self.selected else "#ffffff")
            p.setPen(QPen(color, 2 if i == self.selected else 1, Qt.SolidLine if i == self.selected else Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawRect(target)
        if self._draft:
            p.setPen(QPen(QColor(theme.ACCENT), 2, Qt.DashLine))
            p.drawRect(self.to_view(self._draft))
        p.end()


class BlurDialog(QDialog):
    """Kaydedince `produced(yeni_dosya, süre)` yayar."""

    produced = Signal(object, object)  # Path, float | None

    def __init__(self, path: Path, crf: int = 20, parent: QWidget | None = None):
        super().__init__(parent)
        self.path = Path(path)
        self.crf = crf
        self.setObjectName("settings")
        self.setWindowTitle(t(f"ekran - Bulanıklaştır: {self.path.name}", f"ekran - Blur: {self.path.name}"))
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setStyleSheet(theme.STYLE + theme.checkbox_style())
        self.info = convert.probe(self.path)
        if not self.info.width or not self.info.height:
            raise convert.ConvertError(t("Videonun boyutu okunamadı.", "Could not read the video size."))
        self.duration = self.info.duration or 0.0
        self._job: BackgroundJob | None = None
        self._frame_job: BackgroundJob | None = None
        self._frame_wanted: float | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(8)
        title = QLabel(t("Gizlenecek alanları seç", "Select areas to hide"))
        title.setFont(theme.font(13, bold=True))
        root.addWidget(title)
        hint = QLabel(t("Sürükleyerek kutu çiz · kutuyu sürükleyerek taşı · sağ tık ya da Delete: sil. "
                        "Kutular videonun tamamına uygulanır.",
                        "Drag to draw a box · drag a box to move it · right-click or Delete to remove. "
                        "Boxes apply to the whole video."))
        hint.setObjectName("dim")
        hint.setWordWrap(True)
        root.addWidget(hint)

        self.canvas = BoxCanvas(QSize(self.info.width, self.info.height))
        self.canvas.changed.connect(self._update_buttons)
        root.addWidget(self.canvas, 1)

        # zaman
        trow = QHBoxLayout()
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, max(0, int(self.duration * 10)))
        self.slider.valueChanged.connect(self._on_slider)
        self.time_label = QLabel()
        self.time_label.setObjectName("dim")
        trow.addWidget(self.slider, 1)
        trow.addWidget(self.time_label)
        root.addLayout(trow)
        self._seek_timer = QTimer(self)
        self._seek_timer.setSingleShot(True)
        self._seek_timer.setInterval(120)
        self._seek_timer.timeout.connect(lambda: self._load_frame(self.slider.value() / 10))

        # etki
        mrow = QHBoxLayout()
        mrow.setSpacing(0)
        mrow.addWidget(QLabel(t("Etki:  ", "Effect:  ")))
        self.mode_group = QButtonGroup(self)
        self.mode_buttons: dict[str, QPushButton] = {}
        names = {"blur": "segmentLeft", "pixel": "segment", "black": "segmentRight"}
        for key, label in MODE_LABELS.items():
            b = QPushButton(label)
            b.setObjectName(names[key])
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.set_mode(k))
            self.mode_group.addButton(b)
            self.mode_buttons[key] = b
            mrow.addWidget(b)
        mrow.addStretch(1)
        self.clear_btn = QPushButton(t("Tümünü temizle", "Clear all"))
        self.clear_btn.setObjectName("flat")
        self.clear_btn.clicked.connect(self.canvas.clear)
        mrow.addWidget(self.clear_btn)
        root.addLayout(mrow)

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
        self.save_btn = QPushButton(t("Gizle ve kaydet", "Hide and save"))
        self.save_btn.setObjectName("primary")
        self.save_btn.clicked.connect(self.save)
        brow.addWidget(self.cancel_btn)
        brow.addWidget(self.save_btn)
        root.addLayout(brow)

        self.set_mode("blur")
        self.resize(900, 680)
        self._update_buttons()
        self.slider.setValue(int(self.duration * 10 / 2))  # ortadaki kare
        self._on_slider(self.slider.value())

    def showEvent(self, e):
        super().showEvent(e)
        theme.dark_title_bar(self)

    def set_mode(self, mode: str) -> None:
        self.mode_buttons[mode].setChecked(True)
        self.canvas.set_mode(mode)

    @property
    def mode(self) -> str:
        return self.canvas.mode

    def _update_buttons(self) -> None:
        busy = self._job is not None
        has = bool(self.canvas.boxes)
        self.save_btn.setEnabled(has and not busy)
        self.clear_btn.setEnabled(has and not busy)
        if not busy:
            n = len(self.canvas.boxes)
            self.status.setText(t(f"{n} alan seçili.", f"{n} area(s) selected.") if n
                                 else t("Henüz alan seçilmedi.", "No areas selected yet."))

    # --- kare ------------------------------------------------------------

    def _on_slider(self, value: int) -> None:
        self.time_label.setText(f"{format_elapsed(value / 10)} / {format_elapsed(self.duration)}")
        self._seek_timer.start()

    def _load_frame(self, seconds: float) -> None:
        if self._frame_job is not None:
            self._frame_wanted = seconds  # biten iş sonrakini başlatır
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
            self.canvas.set_frame(pm)
        elif error:
            log.warning("Kare alınamadı: %s", error)
        if self._frame_wanted is not None:
            t, self._frame_wanted = self._frame_wanted, None
            self._load_frame(t)

    # --- kaydet ----------------------------------------------------------

    def save(self) -> None:
        if self._job or not self.canvas.boxes:
            return
        boxes, mode, recycle = list(self.canvas.boxes), self.mode, self.recycle.isChecked()

        def work(progress):
            out = convert.blur_video(self.path, boxes, mode, crf=self.crf, progress=progress)
            note = ""
            if recycle:
                try:
                    convert.move_to_recycle_bin(self.path)
                except OSError as e:
                    note = str(e)
            return out, note

        job = self._job = BackgroundJob(work, expected=_ERRORS)
        job.progress.connect(lambda pct: self.status.setText(t(f"İşleniyor… %{pct}", f"Processing… {pct}%")))
        job.done.connect(self._on_saved)
        job.failed.connect(self._on_failed)
        for w in (self.canvas, self.slider, self.recycle, *self.mode_buttons.values()):
            w.setEnabled(False)
        self._update_buttons()
        self.status.setStyleSheet("")
        self.status.setText(t("İşleniyor… %0", "Processing… 0%"))
        job.start()

    def _on_saved(self, result) -> None:
        out, note = result
        self._job = None
        if note:
            log.warning("Orijinal taşınamadı: %s", note)
        self.produced.emit(out, self.duration or None)
        self.accept()

    def _on_failed(self, message: str) -> None:
        self._job = None
        for w in (self.canvas, self.slider, self.recycle, *self.mode_buttons.values()):
            w.setEnabled(True)
        self._update_buttons()
        self.status.setStyleSheet("color: #ff8a8b;")
        self.status.setText(t("Olmadı: ", "Failed: ") + message)

    def reject(self) -> None:
        if self._job is not None:
            return  # işlem sürerken kapatma (yarım dosya kalmasın)
        super().reject()


def preview_point(canvas: BoxCanvas, vx: float, vy: float) -> QPoint:
    """Testler için: video koordinatı → pencere noktası."""
    r = canvas.view_rect()
    s = r.width() / canvas.vsize.width()
    return QPoint(round(r.x() + vx * s), round(r.y() + vy * s))
