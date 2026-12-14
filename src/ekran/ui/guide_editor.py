"""Rehber düzenleme penceresi: sayfa yazılmadan önce adımları sil, sırala, başlık ve açıklama yaz.

Görüntüler `guide.prepare_guide` ile önceden çıkarılmıştır; bu pencere yalnız `GuideDraft`'ı
değiştirir. "Rehberi oluştur" ile `accepted` olur, ardından `guide.write_guide` çağrılır.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from ekran.guide import GuideDraft, Step, format_time, step_title
from ekran.i18n import t
from ekran.ui import theme

THUMB = QSize(96, 54)
PREVIEW_W = 560


def _section(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("section")
    return label


class GuideEditor(QDialog):
    def __init__(self, draft: GuideDraft, parent=None):
        super().__init__(parent)
        self.draft = draft
        self._current: Step | None = None
        self._pix = QPixmap()
        self.setWindowTitle(t(f"ekran - Rehberi düzenle: {draft.video.name}",
                              f"ekran - Edit guide: {draft.video.name}"))
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setObjectName("settings")  # koyu yüzey (theme.STYLE)
        self.setStyleSheet(theme.STYLE + """
            QListWidget { background:#18191c; border:1px solid #3a3b40; border-radius:6px; }
            QListWidget::item { padding:4px; }
            QListWidget::item:selected { background:#2f3a52; }
            QPlainTextEdit { background:#17181a; border:1px solid #3a3b40; border-radius:8px;
                             padding:5px; color:#f1f1f3; }
        """)

        self.title_edit = QLineEdit(draft.title)
        self.title_edit.setPlaceholderText(draft.video.stem)

        self.list = QListWidget()
        self.list.setIconSize(THUMB)
        self.list.setMinimumWidth(300)
        self.list.setDragDropMode(QAbstractItemView.InternalMove)  # sürükleyerek sırala
        self.list.setSelectionMode(QAbstractItemView.SingleSelection)
        for s in draft.steps:
            item = QListWidgetItem()
            item.setData(Qt.UserRole, s)
            pix = QPixmap(str(draft.out / s.image))
            if not pix.isNull():
                item.setIcon(QIcon(pix.scaled(THUMB, Qt.KeepAspectRatio, Qt.SmoothTransformation)))
            self.list.addItem(item)
        self._renumber()

        self.preview = QLabel()
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumSize(PREVIEW_W, round(PREVIEW_W * 9 / 16))
        self.meta = QLabel()
        self.meta.setObjectName("dim")
        self.step_title = QLineEdit()
        self.step_note = QPlainTextEdit()
        self.step_note.setPlaceholderText(t("Bu adım için açıklama (isteğe bağlı)",
                                            "Description for this step (optional)"))
        self.step_note.setFixedHeight(90)

        self.up_btn = QPushButton(t("Yukarı", "Up"))
        self.down_btn = QPushButton(t("Aşağı", "Down"))
        self.del_btn = QPushButton(t("Adımı sil", "Delete step"))
        self.del_btn.setToolTip(t("Seçili adımı rehberden çıkar (Delete)", "Remove the selected step (Delete)"))
        self.up_btn.clicked.connect(lambda: self.move(-1))
        self.down_btn.clicked.connect(lambda: self.move(1))
        self.del_btn.clicked.connect(self.delete_current)

        self.ok_btn = QPushButton(t("Rehberi oluştur", "Make guide"))
        self.ok_btn.setObjectName("primary")
        self.ok_btn.setDefault(True)
        self.ok_btn.clicked.connect(self.accept)
        cancel = QPushButton(t("Vazgeç", "Cancel"))
        cancel.clicked.connect(self.reject)

        left = QVBoxLayout()
        left.addWidget(_section(t("ADIMLAR · SÜRÜKLEYEREK SIRALA", "STEPS · DRAG TO REORDER")))
        left.addWidget(self.list, 1)
        moves = QHBoxLayout()
        for b in (self.up_btn, self.down_btn, self.del_btn):
            moves.addWidget(b)
        left.addLayout(moves)

        right = QVBoxLayout()
        right.addWidget(self.preview, 1)
        right.addWidget(self.meta)
        right.addWidget(_section(t("ADIM BAŞLIĞI", "STEP TITLE")))
        right.addWidget(self.step_title)
        right.addWidget(_section(t("AÇIKLAMA", "DESCRIPTION")))
        right.addWidget(self.step_note)

        body = QHBoxLayout()
        body.addLayout(left)
        body.addLayout(right, 1)

        top = QHBoxLayout()
        top.addWidget(_section(t("REHBER BAŞLIĞI", "GUIDE TITLE")))
        top.addWidget(self.title_edit, 1)

        bottom = QHBoxLayout()
        if draft.warning:
            warn = QLabel(t("Konuşma yazıya dökülemedi: ", "Couldn't transcribe speech: ") + draft.warning[:160])
            warn.setObjectName("error")
            warn.setWordWrap(True)
            bottom.addWidget(warn, 1)
        bottom.addStretch(1)
        bottom.addWidget(cancel)
        bottom.addWidget(self.ok_btn)

        lay = QVBoxLayout(self)
        lay.addLayout(top)
        lay.addLayout(body, 1)
        lay.addLayout(bottom)

        self.list.installEventFilter(self)  # Delete: seçili adımı sil
        self.list.currentItemChanged.connect(self._on_current)
        self.list.model().rowsMoved.connect(lambda *_: self._renumber())
        self.step_title.textEdited.connect(self._on_title)
        self.step_note.textChanged.connect(self._on_note)
        if self.list.count():
            self.list.setCurrentRow(0)
        theme.dark_title_bar(self)

    # --- liste -----------------------------------------------------------------------

    def steps(self) -> list[Step]:
        return [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())]

    def _renumber(self) -> None:
        for i in range(self.list.count()):
            item = self.list.item(i)
            s: Step = item.data(Qt.UserRole)
            item.setText(f"{i + 1}. {s.title}\n{format_time(s.t)}")
        if ok := getattr(self, "ok_btn", None):
            ok.setEnabled(self.list.count() > 0)

    def _on_current(self, item: QListWidgetItem | None, _prev=None) -> None:
        s: Step | None = item.data(Qt.UserRole) if item else None
        self._current = None  # alanlar doldurulurken değişiklik yazılmasın
        for w in (self.step_title, self.step_note, self.up_btn, self.down_btn, self.del_btn):
            w.setEnabled(s is not None)
        if s is None:
            self._pix = QPixmap()
            self.preview.clear()
            self.meta.clear()
            self.step_title.clear()
            self.step_note.clear()
            return
        self._pix = QPixmap(str(self.draft.out / s.image))
        self._fit_preview()
        meta = format_time(s.t) + (f"  ·  {s.window}" if s.window else "")
        self.meta.setText(meta)
        self.step_title.setPlaceholderText(step_title(s))
        self.step_title.setText(s.text)
        self.step_note.setPlainText(s.note)
        row = self.list.row(item)
        self.up_btn.setEnabled(row > 0)
        self.down_btn.setEnabled(row < self.list.count() - 1)
        self._current = s

    def _fit_preview(self) -> None:
        if self._pix.isNull():
            self.preview.clear()
            return
        self.preview.setPixmap(self._pix.scaled(self.preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        self._fit_preview()

    def _on_title(self, text: str) -> None:
        if self._current is not None:
            self._current.text = text
            self._renumber()

    def _on_note(self) -> None:
        if self._current is not None:
            self._current.note = self.step_note.toPlainText()

    def move(self, delta: int) -> None:
        row = self.list.currentRow()
        new = row + delta
        if row < 0 or not 0 <= new < self.list.count():
            return
        item = self.list.takeItem(row)
        self.list.insertItem(new, item)
        self.list.setCurrentRow(new)
        self._renumber()

    def delete_current(self) -> None:
        row = self.list.currentRow()
        if row < 0:
            return
        self.list.takeItem(row)
        self._renumber()
        if self.list.count():
            self.list.setCurrentRow(min(row, self.list.count() - 1))
        else:
            self._on_current(None)

    def eventFilter(self, obj, e) -> bool:
        if obj is self.list and e.type() == QEvent.KeyPress and e.key() == Qt.Key_Delete:
            self.delete_current()
            return True
        return super().eventFilter(obj, e)

    # --- sonuç ------------------------------------------------------------------------

    def accept(self) -> None:
        if not self.list.count():
            return
        self.draft.steps = self.steps()
        self.draft.title = self.title_edit.text().strip() or self.draft.video.stem
        super().accept()
