"""Kayıt sırasında ekrana çizim: kalem, ok, kutu.

Tuval kaydedilen alanın üstünde saydam bir penceredir ve videoya girer; araç çubuğu kayıttan
dışlanır. Çizim kipinde fare tuvale gider (alttaki uygulamalara tıklanmaz); kipten çıkınca çizimler
ekranda kalır ama tıklamalar alttaki uygulamaya geçer. Temizle ya da kayıt bitince silinir.

Çizimden çıkış: Esc (çizim kipinde sistem genelinde dinlenir; odak nerede olursa olsun çalışır),
sağ tık, araç çubuğunda Bitti ya da çizim kısayolu / kayıt çubuğundaki kalem.
Öbür tuşlar (tuval odaktayken): P kalem · A ok · B kutu · Ctrl+Z geri al · Delete temizle.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from PySide6.QtCore import QLineF, QObject, QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QPushButton, QWidget

from ekran.i18n import t
from ekran.ui import theme
from ekran.ui.hotkey import GlobalHotkey

TOOLS = ("pen", "arrow", "box")
COLORS = ("#e5484d", "#ffd60a", "#30d158", "#0a84ff", "#ffffff")
WIDTH = 5
ESC_HOTKEY_ID = 7  # tepsideki kısayollar 1–6


@dataclass
class Shape:
    tool: str
    color: str
    points: list[QPointF] = field(default_factory=list)

    @property
    def bounds(self) -> QRectF:
        if not self.points:
            return QRectF()
        xs = [p.x() for p in self.points]
        ys = [p.y() for p in self.points]
        return QRectF(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))

    def big_enough(self) -> bool:
        b = self.bounds
        return max(b.width(), b.height()) >= 4


def arrow_head(a: QPointF, b: QPointF, size: float = 18) -> QPolygonF:
    """b ucundaki ok başı üçgeni."""
    angle = math.atan2(b.y() - a.y(), b.x() - a.x())
    left = QPointF(b.x() - size * math.cos(angle - math.pi / 7), b.y() - size * math.sin(angle - math.pi / 7))
    right = QPointF(b.x() - size * math.cos(angle + math.pi / 7), b.y() - size * math.sin(angle + math.pi / 7))
    return QPolygonF([b, left, right])


class DrawCanvas(QWidget):
    """Kaydedilen alanı kaplayan saydam tuval."""

    finished = Signal()     # Esc
    changed = Signal()

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.StrongFocus)
        self.shapes: list[Shape] = []
        self.current: Shape | None = None
        self.tool = "pen"
        self.color = COLORS[0]
        self.drawing = False   # çizim kipi (fare tuvalde)

    # --- kip -------------------------------------------------------------

    def set_drawing(self, on: bool) -> None:
        """Kip değişince pencere bayrakları değişir; Windows'ta yeniden gösterilmesi gerekir."""
        self.drawing = on
        self.setWindowFlag(Qt.WindowTransparentForInput, not on)
        self.setCursor(Qt.CrossCursor if on else Qt.ArrowCursor)
        if on or self.shapes:
            self.show()
            if on:
                self.raise_()
                self.activateWindow()
                self.setFocus()
        else:
            self.hide()
        self.update()

    def set_tool(self, tool: str) -> None:
        if tool in TOOLS:
            self.tool = tool
            self.changed.emit()

    def set_color(self, color: str) -> None:
        self.color = color
        self.changed.emit()

    def undo(self) -> None:
        if self.shapes:
            self.shapes.pop()
            self._after_edit()

    def clear(self) -> None:
        self.shapes.clear()
        self.current = None
        self._after_edit()

    def _after_edit(self) -> None:
        self.changed.emit()
        if not self.drawing and not self.shapes:
            self.hide()
        self.update()

    # --- fare ve klavye ----------------------------------------------------

    def mousePressEvent(self, e):
        if not self.drawing:
            return
        if e.button() == Qt.RightButton:
            self.finished.emit()  # sağ tık: çizimden çık
            return
        if e.button() == Qt.LeftButton:
            p = e.position()
            self.current = Shape(self.tool, self.color, [p, QPointF(p)])

    def mouseMoveEvent(self, e):
        if self.current is None:
            return
        p = e.position()
        if self.current.tool == "pen":
            self.current.points.append(p)
        else:
            self.current.points[-1] = p
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton or self.current is None:
            return
        shape, self.current = self.current, None
        if shape.big_enough():
            self.shapes.append(shape)
            self.changed.emit()
        self.update()

    def keyPressEvent(self, e):
        k = e.key()
        if k == Qt.Key_Escape:
            self.finished.emit()
        elif k == Qt.Key_Z and e.modifiers() & Qt.ControlModifier:
            self.undo()
        elif k in (Qt.Key_Delete, Qt.Key_Backspace):
            self.clear()
        elif k == Qt.Key_P:
            self.set_tool("pen")
        elif k == Qt.Key_A:
            self.set_tool("arrow")
        elif k == Qt.Key_B:
            self.set_tool("box")
        else:
            super().keyPressEvent(e)

    # --- çizim -----------------------------------------------------------

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.drawing:
            # Tamamen saydam piksellere Windows tıklamayı geçirir: neredeyse saydam bir örtü
            # (çerçeve çizilmez: videoya girerdi; kip araç çubuğundan ve imleçten belli)
            p.fillRect(self.rect(), QColor(0, 0, 0, 1))
        for s in [*self.shapes, *([self.current] if self.current else [])]:
            paint_shape(p, s)
        p.end()


def paint_shape(p: QPainter, s: Shape) -> None:
    color = QColor(s.color)
    pen = QPen(color, WIDTH, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    if s.tool == "pen":
        path = QPainterPath(s.points[0])
        for pt in s.points[1:]:
            path.lineTo(pt)
        p.drawPath(path)
    elif s.tool == "arrow":
        a, b = s.points[0], s.points[-1]
        if QLineF(a, b).length() < 1:
            return
        p.drawLine(a, b)
        p.setBrush(color)
        p.drawPolygon(arrow_head(a, b))
    elif s.tool == "box":
        p.drawRoundedRect(QRectF(s.points[0], s.points[-1]).normalized(), 6, 6)


class DrawToolbar(theme.FloatingCard):
    """Araç seçimi; kayıttan dışlanır."""

    def __init__(self, canvas: DrawCanvas, on_done):
        super().__init__(draggable=True, translucent=False)
        self.canvas = canvas
        row = QHBoxLayout(self.card)
        row.setContentsMargins(8, 6, 8, 6)
        row.setSpacing(4)
        self.tool_buttons: dict[str, QPushButton] = {}
        group = QButtonGroup(self)
        labels = {"pen": t("Kalem (P)", "Pen (P)"), "arrow": t("Ok (A)", "Arrow (A)"),
                  "box": t("Kutu (B)", "Box (B)")}
        for tool in TOOLS:
            b = QPushButton(labels[tool].split(" (")[0])
            b.setToolTip(labels[tool])
            b.setCheckable(True)
            b.setObjectName("flat")
            b.clicked.connect(lambda _=False, x=tool: canvas.set_tool(x))
            group.addButton(b)
            self.tool_buttons[tool] = b
            row.addWidget(b)
        row.addSpacing(6)
        self.color_buttons: dict[str, QPushButton] = {}
        for c in COLORS:
            b = QPushButton()
            b.setFixedSize(QSize(20, 20))
            b.setToolTip(c)
            b.clicked.connect(lambda _=False, x=c: canvas.set_color(x))
            self.color_buttons[c] = b
            row.addWidget(b)
        row.addSpacing(6)
        self.undo_btn = QPushButton(t("Geri al", "Undo"))
        self.undo_btn.setToolTip(t("Son çizimi sil (Ctrl+Z)", "Remove the last drawing (Ctrl+Z)"))
        self.undo_btn.clicked.connect(canvas.undo)
        self.clear_btn = QPushButton(t("Temizle", "Clear"))
        self.clear_btn.setToolTip(t("Bütün çizimleri sil (Delete)", "Remove all drawings (Delete)"))
        self.clear_btn.clicked.connect(canvas.clear)
        self.done_btn = QPushButton(t("Bitti  ·  Esc", "Done  ·  Esc"))
        self.done_btn.setObjectName("primary")
        self.done_btn.setToolTip(t("Çizimden çık; çizimler ekranda kalır (Esc ya da sağ tık)",
                                     "Leave drawing mode; drawings stay on screen (Esc or right-click)"))
        self.done_btn.clicked.connect(on_done)
        for b in (self.undo_btn, self.clear_btn, self.done_btn):
            if b is not self.done_btn:
                b.setObjectName("flat")
            row.addWidget(b)
        for b in (*self.tool_buttons.values(), *self.color_buttons.values(),
                  self.undo_btn, self.clear_btn, self.done_btn):
            b.setCursor(Qt.PointingHandCursor)
        self.card.setStyleSheet(
            "QPushButton#flat:checked { background: rgba(255,255,255,0.18); color: white;"
            " border-radius: 6px; }")
        canvas.changed.connect(self.sync)
        self.sync()
        theme.exclude_from_capture(self)

    def sync(self) -> None:
        self.tool_buttons[self.canvas.tool].setChecked(True)
        for c, b in self.color_buttons.items():
            on = c == self.canvas.color
            ring = "white" if on else "rgba(255,255,255,50)"
            b.setStyleSheet(f"background:{c}; border:{3 if on else 1}px solid {ring}; border-radius:10px;")
        has = bool(self.canvas.shapes)
        self.undo_btn.setEnabled(has)
        self.clear_btn.setEnabled(has)


class DrawOverlay(QObject):
    """Tuval ve araç çubuğunu birlikte yönetir."""

    mode_changed = Signal(bool)

    def __init__(self):
        super().__init__()
        self.canvas: DrawCanvas | None = None
        self.toolbar: DrawToolbar | None = None
        self.area = QRect()
        self.esc: GlobalHotkey | None = None  # yalnız çizim kipinde kayıtlı

    @property
    def drawing(self) -> bool:
        return self.canvas is not None and self.canvas.drawing

    def toggle(self, area: QRect) -> None:
        self.set_drawing(not self.drawing, area)

    def set_drawing(self, on: bool, area: QRect | None = None) -> None:
        if on and self.canvas is None:
            self.canvas = DrawCanvas()
            self.canvas.finished.connect(lambda: self.set_drawing(False))
            self.toolbar = DrawToolbar(self.canvas, lambda: self.set_drawing(False))
        if self.canvas is None:
            return
        if area is not None and area != self.area:
            self.area = QRect(area)
            self.canvas.setGeometry(self.area)
        self.canvas.set_drawing(on)
        self._set_esc(on)
        if on:
            self.toolbar.adjustSize()
            x = self.area.center().x() - self.toolbar.width() // 2
            y = self.area.bottom() - self.toolbar.height() - 16
            self.toolbar.move(x, y)
            self.toolbar.show()
            self.toolbar.raise_()
        else:
            self.toolbar.hide()
        self.mode_changed.emit(on)

    def _set_esc(self, on: bool) -> None:
        """Esc'i çizim kipinde sistem genelinde al; kipten çıkınca öbür uygulamalara bırak."""
        if self.esc is None:
            self.esc = GlobalHotkey("Esc", ESC_HOTKEY_ID, allow_bare=True)
            self.esc.activated.connect(lambda: self.set_drawing(False))
        if on and not self.esc.registered:
            self.esc.register()
        elif not on:
            self.esc.unregister()

    def stop(self) -> None:
        """Kayıt bitti: çizimleri sil, pencereleri kapat."""
        was = self.drawing
        if self.esc:
            self.esc.unregister()
        if self.canvas:
            self.canvas.close()
            self.canvas.deleteLater()
            self.canvas = None
        if self.toolbar:
            self.toolbar.close()
            self.toolbar.deleteLater()
            self.toolbar = None
        self.area = QRect()
        if was:
            self.mode_changed.emit(False)
