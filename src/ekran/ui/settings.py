"""Ayarlar penceresi: kayıt klasörü, kalite, kısayollar, ses."""

from __future__ import annotations

import dataclasses
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDialog,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ekran.config import AUDIO_MODES, Settings
from ekran.ui import theme
from ekran.ui.hotkey import parse_hotkey

AUDIO_LABELS = {
    "system": "Sistem sesi",
    "mic": "Mikrofon",
    "both": "Sistem sesi + mikrofon",
    "none": "Ses yok",
}
QUALITY_LABELS = {"low": "Düşük", "medium": "Orta", "high": "Yüksek"}
QUALITY_HINTS = {
    "low": "Küçük dosya; ince yazılar biraz bulanıklaşabilir.",
    "medium": "Önerilen: net görüntü, makul dosya boyutu.",
    "high": "En net görüntü; dosya yaklaşık 2 kat büyük.",
}

_MOD_ORDER = (
    (Qt.ControlModifier, "Ctrl"),
    (Qt.ShiftModifier, "Shift"),
    (Qt.AltModifier, "Alt"),
    (Qt.MetaModifier, "Win"),
)


def hotkey_from_key(key: int, mods) -> str | None:
    """Qt tuş + değiştiriciler → 'Ctrl+Shift+R'. Desteklenmeyen tuşta None."""
    if Qt.Key_A <= key <= Qt.Key_Z or Qt.Key_0 <= key <= Qt.Key_9:
        name = chr(key)
    elif Qt.Key_F1 <= key <= Qt.Key_F24:
        name = f"F{key - Qt.Key_F1 + 1}"
    else:
        return None
    parts = [label for flag, label in _MOD_ORDER if mods & flag]
    return "+".join([*parts, name])


class HotkeyButton(QPushButton):
    """Tıklayınca tuş birleşimini dinleyen düğme."""

    changed = Signal(str)
    problem = Signal(str)

    def __init__(self, text: str):
        super().__init__(text)
        self.setObjectName("hotkey")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.value = text
        self.toggled.connect(self._on_toggled)

    def _on_toggled(self, on: bool) -> None:
        if on:
            self.setText("Tuşlara bas…  (Esc: vazgeç)")
            self.grabKeyboard()
        else:
            self.releaseKeyboard()
            self.setText(self.value)

    def set_value(self, text: str) -> None:
        self.value = text
        if not self.isChecked():
            self.setText(text)

    def keyPressEvent(self, e):
        if not self.isChecked():
            return super().keyPressEvent(e)
        key = e.key()
        if key == Qt.Key_Escape:
            self.setChecked(False)
            return
        if key in (Qt.Key_Control, Qt.Key_Shift, Qt.Key_Alt, Qt.Key_Meta, Qt.Key_AltGr):
            return  # yalnız değiştirici: tuşun gelmesini bekle
        text = hotkey_from_key(key, e.modifiers())
        if text is None:
            self.problem.emit("Bu tuş kullanılamaz; harf, rakam ya da F1-F24 seç.")
            return
        try:
            parse_hotkey(text)
        except ValueError as err:
            self.problem.emit(str(err))
            return
        self.value = text
        self.setChecked(False)
        self.changed.emit(text)


class SettingsDialog(QDialog):
    """Ayarların kopyası üzerinde çalışır; Kaydet'te `result_settings` dolar."""

    def __init__(self, settings: Settings, has_mic: bool | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("settings")
        self.setWindowTitle("ekran - Ayarlar")
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setStyleSheet(theme.STYLE)
        self.setMinimumWidth(500)
        self.draft = dataclasses.replace(settings)
        self.result_settings: Settings | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(6)

        title = QLabel("Ayarlar")
        title.setFont(theme.font(14, bold=True))
        root.addWidget(title)
        root.addSpacing(8)

        # kayıt klasörü
        root.addWidget(self._section("KAYIT KLASÖRÜ"))
        row = QHBoxLayout()
        self.folder = QLineEdit(str(self.draft.output_dir))
        self.folder.setReadOnly(True)
        self.folder.setFocusPolicy(Qt.NoFocus)
        self.folder.setToolTip(str(self.draft.output_dir))
        btn_folder = QPushButton("Değiştir…")
        btn_folder.setIcon(theme.glyph("folder"))
        btn_folder.clicked.connect(self._choose_folder)
        row.addWidget(self.folder, 1)
        row.addWidget(btn_folder)
        root.addLayout(row)
        root.addSpacing(12)

        # kalite
        root.addWidget(self._section("KALİTE"))
        seg = QHBoxLayout()
        seg.setSpacing(0)
        self.quality_group = QButtonGroup(self)
        self.quality_buttons: dict[str, QPushButton] = {}
        names = {"low": "segmentLeft", "medium": "segment", "high": "segmentRight"}
        for key, label in QUALITY_LABELS.items():
            b = QPushButton(label)
            b.setObjectName(names[key])
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setChecked(key == self.draft.quality)
            b.clicked.connect(lambda _=False, k=key: self._set_quality(k))
            self.quality_group.addButton(b)
            self.quality_buttons[key] = b
            seg.addWidget(b)
        seg.addStretch(1)
        root.addLayout(seg)
        self.quality_hint = QLabel(QUALITY_HINTS[self.draft.quality])
        self.quality_hint.setObjectName("dim")
        root.addWidget(self.quality_hint)
        root.addSpacing(12)

        # kısayollar
        root.addWidget(self._section("KISAYOLLAR"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        self.hk_full = HotkeyButton(self.draft.hotkey)
        self.hk_region = HotkeyButton(self.draft.region_hotkey)
        for i, (label, btn) in enumerate(
            (("Tam ekran kaydı başlat / durdur", self.hk_full),
             ("Alan seçip kaydet", self.hk_region))
        ):
            grid.addWidget(QLabel(label), i, 0)
            grid.addWidget(btn, i, 1)
            btn.problem.connect(self._show_error)
            btn.changed.connect(lambda *_: self._validate())
            btn.toggled.connect(self._on_capture)
        grid.setColumnStretch(0, 1)
        root.addLayout(grid)
        root.addSpacing(12)

        # ses
        root.addWidget(self._section("SES"))
        self.audio = QComboBox()
        for mode in ("system", "mic", "both", "none"):
            label = AUDIO_LABELS[mode]
            if has_mic is False and mode in ("mic", "both"):
                label += "  (mikrofon bulunamadı)"
            self.audio.addItem(label, mode)
        self.audio.setCurrentIndex(self.audio.findData(self.draft.audio))
        root.addWidget(self.audio)

        root.addSpacing(10)
        self.error = QLabel("")
        self.error.setObjectName("error")
        self.error.setWordWrap(True)
        root.addWidget(self.error)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("İptal")
        cancel.clicked.connect(self.reject)
        self.save_btn = QPushButton("Kaydet")
        self.save_btn.setObjectName("primary")
        self.save_btn.setDefault(True)
        self.save_btn.clicked.connect(self._save)
        buttons.addWidget(cancel)
        buttons.addWidget(self.save_btn)
        root.addLayout(buttons)

    @staticmethod
    def _section(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("section")
        return label

    def showEvent(self, e):
        super().showEvent(e)
        theme.dark_title_bar(self)

    # --- olaylar ---------------------------------------------------------

    def _choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Kayıt klasörünü seç", self.folder.text())
        if folder:
            self.folder.setText(str(Path(folder)))
            self.folder.setToolTip(str(Path(folder)))

    def _set_quality(self, key: str) -> None:
        self.quality_buttons[key].setChecked(True)
        self.quality_hint.setText(QUALITY_HINTS[key])

    def _on_capture(self, on: bool) -> None:
        if on:
            self.error.setText("")
        # dinlerken Enter Kaydet'e gitmesin
        self.save_btn.setDefault(not on)

    def _show_error(self, text: str) -> None:
        self.error.setText(text)

    def _validate(self) -> bool:
        if self.hk_full.value.lower() == self.hk_region.value.lower():
            self.error.setText("İki kısayol aynı olamaz.")
            return False
        self.error.setText("")
        return True

    def selected_quality(self) -> str:
        return next(k for k, b in self.quality_buttons.items() if b.isChecked())

    def _save(self) -> None:
        if not self._validate():
            return
        self.result_settings = dataclasses.replace(
            self.draft,
            output_dir=Path(self.folder.text()),
            quality=self.selected_quality(),
            hotkey=self.hk_full.value,
            region_hotkey=self.hk_region.value,
            audio=self.audio.currentData() if self.audio.currentData() in AUDIO_MODES else "system",
        )
        self.accept()
