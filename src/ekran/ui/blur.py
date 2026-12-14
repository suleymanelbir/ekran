"""Bulanıklaştırma düzenleyicisi: videonun bir karesi üzerinde gizlenecek alanlar seçilir.

Kutular varsayılan olarak videonun tamamına uygulanır; seçili kutuya zaman aralığı verilebilir
(yalnız şu saniyeler arası). Sonuç yeni bir dosyadır (<ad>_gizli.mp4); istenirse orijinal
Geri Dönüşüm Kutusu'na taşınır (geri alınabilir).

Kullanım: sürükle → yeni kutu · kutuyu sürükle → taşı · seçili kutunun tutamaçları → boyutlandır ·
sağ tık ya da Delete → sil.
"""

from __future__ import annotations

import dataclasses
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

HANDLE = 8  # tutamaç boyu (pencere pikseli)
# tutamaç adı: hangi kenarlar oynar (sol, üst, sağ, alt)
HANDLES = {
    "nw": (1, 1, 0, 0), "n": (0, 1, 0, 0), "ne": (0, 1, 1, 0), "e": (0, 0, 1, 0),
    "se": (0, 0, 1, 1), "s": (0, 0, 0, 1), "sw": (1, 0, 0, 1), "w": (1, 0, 0, 0),
}
HANDLE_CURSORS = {
    "nw": Qt.SizeFDiagCursor, "se": Qt.SizeFDiagCursor, "ne": Qt.SizeBDiagCursor,
    "sw": Qt.SizeBDiagCursor, "n": Qt.SizeVerCursor, "s": Qt.SizeVerCursor,
    "e": Qt.SizeHorCursor, "w": Qt.SizeHorCursor,
}


def resize_box(orig: Box, handle: str, x: float, y: float, vw: int, vh: int,
               min_size: int = convert.MIN_BOX) -> Box:
    """Tutamaç (x, y) video noktasına çekilince kutunun yeni hali; karşı kenar sabit kalır."""
    ml, mt, mr, mb = HANDLES[handle]
    left, top = orig.x, orig.y
    right, bottom = orig.x + orig.width, orig.y + orig.height
    x, y = max(0, min(round(x), vw)), max(0, min(round(y), vh))
    if ml:
        left = min(x, right - min_size)
    if mr:
        right = max(x, left + min_size)
    if mt:
        top = min(y, bottom - min_size)
    if mb:
        bottom = max(y, top + min_size)
    left, top = max(0, left), max(0, top)
    right, bottom = min(vw, right), min(vh, bottom)
    return dataclasses.replace(orig, x=left, y=top, width=right - left, height=bottom - top)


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
        self._resizing: tuple[int, str, Box] | None = None
        self.time = 0.0  # gösterilen karenin saniyesi (zamanlı kutular buna göre soluk)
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

    def handle_rects(self, b: Box) -> dict[str, QRectF]:
        r = self.to_view(b)
        xs = {"w": r.left(), "c": r.center().x(), "e": r.right()}
        ys = {"n": r.top(), "c": r.center().y(), "s": r.bottom()}
        out = {}
        for name in HANDLES:
            hx = xs["w" if "w" in name else "e" if "e" in name else "c"]
            hy = ys["n" if "n" in name else "s" if "s" in name else "c"]
            out[name] = QRectF(hx - HANDLE / 2, hy - HANDLE / 2, HANDLE, HANDLE)
        return out

    def handle_at(self, p: QPointF) -> str | None:
        """Seçili kutunun tutamacı (biraz geniş tutulur, kolay yakalansın)."""
        if self.selected is None:
            return None
        for name, r in self.handle_rects(self.boxes[self.selected]).items():
            if r.adjusted(-3, -3, 3, 3).contains(p):
                return name
        return None

    def set_box(self, i: int, box: Box) -> None:
        self.boxes[i] = box
        self.changed.emit()
        self.update()

    def set_time(self, seconds: float) -> None:
        self.time = seconds
        self.update()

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
        handle = self.handle_at(pos)
        if handle is not None:
            self._resizing = (self.selected, handle, self.boxes[self.selected])
        elif hit is not None:
            self.selected = hit
            self._moving = (hit, self.to_video(pos), self.boxes[hit])
            self.setCursor(Qt.SizeAllCursor)
        else:
            self.selected = None
            self._drag_origin = self.to_video(pos)
            self._draft = None
        self.changed.emit()  # seçim değişti: zaman satırı güncellensin
        self.update()

    def mouseMoveEvent(self, e):
        pos = e.position()
        if self._resizing:
            i, handle, orig = self._resizing
            now = self.to_video(pos)
            self.boxes[i] = resize_box(orig, handle, now.x(), now.y(),
                                       self.vsize.width(), self.vsize.height())
            self.update()
        elif self._moving:
            i, start, orig = self._moving
            now = self.to_video(pos)
            dx, dy = round(now.x() - start.x()), round(now.y() - start.y())
            vw, vh = self.vsize.width(), self.vsize.height()
            x = max(0, min(orig.x + dx, vw - orig.width))
            y = max(0, min(orig.y + dy, vh - orig.height))
            self.boxes[i] = dataclasses.replace(orig, x=x, y=y)
            self.update()
        elif self._drag_origin is not None:
            a, b = self._drag_origin, self.to_video(pos)
            self._draft = Box(round(min(a.x(), b.x())), round(min(a.y(), b.y())),
                              round(abs(b.x() - a.x())), round(abs(b.y() - a.y())))
            self.update()
        elif (handle := self.handle_at(pos)) is not None:
            self.setCursor(HANDLE_CURSORS[handle])
        else:
            self.setCursor(Qt.SizeAllCursor if self.box_at(pos) is not None else Qt.CrossCursor)

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        if self._moving or self._resizing:
            self._moving = self._resizing = None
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
            active = b.active_at(self.time)
            if active:
                self._preview(p, b, target)  # bu karede etkin olmayan kutu yalnız çerçeve
            color = QColor(theme.ACCENT if i == self.selected else "#ffffff")
            if not active:
                color.setAlpha(140)
            p.setPen(QPen(color, 2 if i == self.selected else 1, Qt.SolidLine if i == self.selected else Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawRect(target)
            if b.timed:
                p.setFont(theme.font(8))
                label = box_time_label(b)
                tw = p.fontMetrics().horizontalAdvance(label) + 8
                tag = QRectF(target.left(), target.top() - 16, tw, 15)
                if tag.top() < 0:
                    tag.moveTop(target.top() + 1)
                p.fillRect(tag, QColor(0, 0, 0, 170))
                p.setPen(color)
                p.drawText(tag, Qt.AlignCenter, label)
        if self.selected is not None and self.selected < len(self.boxes):
            p.setPen(QPen(QColor(theme.ACCENT), 1))
            p.setBrush(QColor("#ffffff"))
            for r in self.handle_rects(self.boxes[self.selected]).values():
                p.drawRect(r)
        if self._draft:
            p.setPen(QPen(QColor(theme.ACCENT), 2, Qt.DashLine))
            p.drawRect(self.to_view(self._draft))
        p.end()


def fmt_tenths(sec: float) -> str:
    """0:03.5 biçimi (aralıklar saniyenin onda biri hassasiyetinde)."""
    tenths = round(sec * 10)
    m, rest = divmod(tenths, 600)
    return f"{m}:{rest // 10:02d}.{rest % 10}"


def box_time_label(b: Box) -> str:
    start = fmt_tenths(b.start or 0)
    end = fmt_tenths(b.end) if b.end is not None else t("son", "end")
    return f"{start} – {end}"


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
        hint = QLabel(t("Sürükleyerek kutu çiz · kutuyu sürükleyerek taşı · tutamaçlarla boyutlandır · "
                        "sağ tık ya da Delete: sil. Kutu varsayılan olarak videonun tamamında; aşağıdan "
                        "yalnız belli saniyelere sınırlayabilirsin.",
                        "Drag to draw a box · drag a box to move it · drag its handles to resize · "
                        "right-click or Delete to remove. A box covers the whole video unless you limit "
                        "it to certain seconds below."))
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

        # seçili kutunun zaman aralığı
        rrow = QHBoxLayout()
        rrow.setSpacing(6)
        self.range_label = QLabel()
        self.range_label.setObjectName("dim")
        self.from_btn = QPushButton(t("Buradan başlasın", "Start here"))
        self.from_btn.setToolTip(t("Seçili kutu, gösterilen saniyeden itibaren gizlesin",
                                     "The selected box hides from the current second"))
        self.from_btn.clicked.connect(lambda: self.set_box_time(start=self.current_time))
        self.to_btn = QPushButton(t("Burada bitsin", "End here"))
        self.to_btn.setToolTip(t("Seçili kutu, gösterilen saniyede gizlemeyi bıraksın",
                                   "The selected box stops hiding at the current second"))
        self.to_btn.clicked.connect(lambda: self.set_box_time(end=self.current_time))
        self.whole_btn = QPushButton(t("Tüm video", "Whole video"))
        self.whole_btn.setToolTip(t("Seçili kutu videonun tamamında gizlesin",
                                      "The selected box hides for the whole video"))
        self.whole_btn.clicked.connect(lambda: self.set_box_time(whole=True))
        for b in (self.from_btn, self.to_btn, self.whole_btn):
            b.setObjectName("flat")
            b.setCursor(Qt.PointingHandCursor)
        rrow.addWidget(self.range_label, 1)
        rrow.addWidget(self.from_btn)
        rrow.addWidget(self.to_btn)
        rrow.addWidget(self.whole_btn)
        root.addLayout(rrow)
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

    @property
    def current_time(self) -> float:
        return self.slider.value() / 10

    def selected_box(self) -> Box | None:
        i = self.canvas.selected
        return self.canvas.boxes[i] if i is not None and i < len(self.canvas.boxes) else None

    def set_box_time(self, start: float | None = None, end: float | None = None,
                     whole: bool = False) -> None:
        """Seçili kutunun aralığını değiştir; başlangıç bitişi geçerse diğer uç da kayar."""
        b = self.selected_box()
        if b is None:
            return
        if whole:
            b = dataclasses.replace(b, start=None, end=None)
        elif start is not None:
            new_end = b.end if b.end is None or b.end > start else None
            b = dataclasses.replace(b, start=start if start > 0 else None, end=new_end)
        elif end is not None:
            new_start = b.start if b.start is None or b.start < end else None
            b = dataclasses.replace(b, start=new_start,
                                    end=end if end < self.duration - 0.05 else None)
        self.canvas.set_box(self.canvas.selected, b)

    def _update_buttons(self) -> None:
        busy = self._job is not None
        has = bool(self.canvas.boxes)
        self.save_btn.setEnabled(has and not busy)
        self.clear_btn.setEnabled(has and not busy)
        sel = self.selected_box()
        for b in (self.from_btn, self.to_btn, self.whole_btn):
            b.setEnabled(sel is not None and not busy)
        self.whole_btn.setEnabled(sel is not None and sel.timed and not busy)
        if sel is None:
            self.range_label.setText(t("Bir kutu seç: zaman aralığını buradan ayarla.",
                                       "Select a box to set its time range here."))
        elif sel.timed:
            self.range_label.setText(t(f"Seçili kutu: {box_time_label(sel)}",
                                       f"Selected box: {box_time_label(sel)}"))
        else:
            self.range_label.setText(t("Seçili kutu: videonun tamamı", "Selected box: whole video"))
        if not busy:
            n = len(self.canvas.boxes)
            self.status.setText(t(f"{n} alan seçili.", f"{n} area(s) selected.") if n
                                 else t("Henüz alan seçilmedi.", "No areas selected yet."))

    # --- kare ------------------------------------------------------------

    def _on_slider(self, value: int) -> None:
        self.time_label.setText(f"{format_elapsed(value / 10)} / {format_elapsed(self.duration)}")
        self.canvas.set_time(value / 10)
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
