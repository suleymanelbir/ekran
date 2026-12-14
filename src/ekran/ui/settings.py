"""Ayarlar penceresi: Genel (klasör, kalite, kısayollar, ses) ve Paylaşım (webhook)."""

from __future__ import annotations

import dataclasses
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ekran.config import AUDIO_MODES, Settings
from ekran.share.webhook import ShareError, check_url
from ekran.ui import theme
from ekran.ui.hotkey import parse_hotkey
from ekran.ui.share import TestJob

AUDIO_LABELS = {
    "system": "Sistem sesi",
    "mic": "Mikrofon",
    "both": "Sistem sesi + mikrofon",
    "none": "Ses yok",
}
KEY_LABELS = {
    "off": "Gösterme",
    "shortcuts": "Yalnız kısayollar (Ctrl+C, Enter, Esc…)",
    "all": "Tüm tuşlar",
}
KEY_HINTS = {
    "off": "",
    "shortcuts": "Düz yazılan harfler gösterilmez; parola gibi yazılar videoya girmez.",
    "all": "Dikkat: yazdığın her şey (parolalar dahil) videoda görünür.",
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
        self.setStyleSheet(theme.STYLE + theme.checkbox_style())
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

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        general = QWidget()
        gen = QVBoxLayout(general)
        gen.setContentsMargins(0, 14, 0, 0)
        gen.setSpacing(6)

        # kayıt klasörü
        gen.addWidget(self._section("KAYIT KLASÖRÜ"))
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
        gen.addLayout(row)
        gen.addSpacing(12)

        # kalite
        gen.addWidget(self._section("KALİTE"))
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
        gen.addLayout(seg)
        self.quality_hint = QLabel(QUALITY_HINTS[self.draft.quality])
        self.quality_hint.setObjectName("dim")
        gen.addWidget(self.quality_hint)
        gen.addSpacing(12)

        # kısayollar
        gen.addWidget(self._section("KISAYOLLAR"))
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
        gen.addLayout(grid)
        gen.addSpacing(12)

        # ses
        gen.addWidget(self._section("SES"))
        self.audio = QComboBox()
        for mode in ("system", "mic", "both", "none"):
            label = AUDIO_LABELS[mode]
            if has_mic is False and mode in ("mic", "both"):
                label += "  (mikrofon bulunamadı)"
            self.audio.addItem(label, mode)
        self.audio.setCurrentIndex(self.audio.findData(self.draft.audio))
        gen.addWidget(self.audio)
        gen.addSpacing(12)

        # tuş ve tıklama gösterimi
        gen.addWidget(self._section("KAYITTA GÖSTER"))
        krow = QHBoxLayout()
        krow.addWidget(QLabel("Tuşlar"))
        self.show_keys = QComboBox()
        for mode, label in KEY_LABELS.items():
            self.show_keys.addItem(label, mode)
        self.show_keys.setCurrentIndex(max(0, self.show_keys.findData(self.draft.show_keys)))
        self.show_keys.currentIndexChanged.connect(self._update_key_hint)
        krow.addWidget(self.show_keys, 1)
        gen.addLayout(krow)
        self.key_hint = QLabel()
        self.key_hint.setObjectName("dim")
        self.key_hint.setWordWrap(True)
        gen.addWidget(self.key_hint)
        self.show_clicks = QCheckBox("Fare tıklamalarını göster")
        self.show_clicks.setChecked(self.draft.show_clicks)
        gen.addWidget(self.show_clicks)
        self._update_key_hint()
        gen.addStretch(1)
        self.tabs.addTab(general, "Genel")
        self.tabs.addTab(self._share_page(), "Paylaşım")
        root.addWidget(self.tabs)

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

    def _share_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 14, 0, 0)
        lay.setSpacing(6)
        intro = QLabel(
            "Kayıt bittiğinde videoyu bir webhook adresine gönder (ör. n8n Webhook düğümü). "
            "Video <b>data</b> alanında, multipart/form-data ile gider. Varsayılan kapalı."
        )
        intro.setObjectName("dim")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        lay.addSpacing(8)

        self.share_enabled = QCheckBox("Webhook paylaşımını aç")
        self.share_enabled.setChecked(self.draft.share_enabled)
        self.share_enabled.toggled.connect(self._update_share_state)
        lay.addWidget(self.share_enabled)
        lay.addSpacing(8)

        lay.addWidget(self._section("WEBHOOK ADRESİ"))
        self.webhook_url = QLineEdit(self.draft.webhook_url)
        self.webhook_url.setPlaceholderText("https://n8n.ornek.com/webhook/ekran")
        self.webhook_url.textChanged.connect(lambda *_: self._update_share_state())
        lay.addWidget(self.webhook_url)
        lay.addSpacing(8)

        lay.addWidget(self._section("BELİRTEÇ (İSTEĞE BAĞLI)"))
        self.webhook_token = QLineEdit(self.draft.webhook_token)
        self.webhook_token.setEchoMode(QLineEdit.Password)
        self.webhook_token.setPlaceholderText("Authorization başlığı; tek kelimeyse Bearer eklenir")
        lay.addWidget(self.webhook_token)
        token_hint = QLabel("Belirteç bu bilgisayarda ayarlar.json dosyasında düz metin olarak saklanır.")
        token_hint.setObjectName("dim")
        token_hint.setWordWrap(True)
        lay.addWidget(token_hint)
        lay.addSpacing(8)

        self.share_auto = QCheckBox("Kayıt bitince sormadan gönder")
        self.share_auto.setChecked(self.draft.share_auto)
        lay.addWidget(self.share_auto)
        auto_hint = QLabel("Kapalıyken bitti bildiriminde Gönder düğmesi çıkar.")
        auto_hint.setObjectName("dim")
        lay.addWidget(auto_hint)
        lay.addSpacing(10)

        row = QHBoxLayout()
        self.test_btn = QPushButton("Bağlantıyı dene")
        self.test_btn.setIcon(theme.glyph("send"))
        self.test_btn.clicked.connect(self._test_webhook)
        row.addWidget(self.test_btn)
        self.test_result = QLabel("")
        self.test_result.setObjectName("dim")
        self.test_result.setWordWrap(True)
        row.addWidget(self.test_result, 1)
        lay.addLayout(row)
        lay.addStretch(1)
        self._test_job: TestJob | None = None
        self._update_share_state()
        return page

    def _update_share_state(self, *_) -> None:
        on = self.share_enabled.isChecked()
        for w in (self.webhook_url, self.webhook_token, self.share_auto):
            w.setEnabled(on)
        self.test_btn.setEnabled(bool(self.webhook_url.text().strip()) and self._test_job is None)

    def _test_webhook(self) -> None:
        try:
            url = check_url(self.webhook_url.text())
        except ShareError as e:
            self._set_test_result(str(e), ok=False)
            return
        self._set_test_result("Gönderiliyor…", ok=None)
        job = self._test_job = TestJob(url, self.webhook_token.text())
        job.done.connect(lambda r: self._on_test_done(f"Çalışıyor: sunucu {r.status} döndü.", True))
        job.failed.connect(lambda m: self._on_test_done(m, False))
        self.test_btn.setEnabled(False)
        job.start()

    def _on_test_done(self, text: str, ok: bool) -> None:
        self._test_job = None
        self._set_test_result(text, ok)
        self._update_share_state()

    def _set_test_result(self, text: str, ok: bool | None) -> None:
        color = {True: theme.SUCCESS, False: "#ff8a8b"}.get(ok, theme.TEXT_DIM)
        self.test_result.setStyleSheet(f"color: {color}; font-size: 9pt;")
        self.test_result.setText(text)

    @staticmethod
    def _section(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("section")
        return label

    def showEvent(self, e):
        super().showEvent(e)
        theme.dark_title_bar(self)

    # --- olaylar ---------------------------------------------------------

    def _update_key_hint(self, *_) -> None:
        mode = self.show_keys.currentData()
        self.key_hint.setText(KEY_HINTS.get(mode, ""))
        self.key_hint.setStyleSheet("color: #ff8a8b;" if mode == "all" else "")
        self.key_hint.setVisible(bool(KEY_HINTS.get(mode)))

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
        if self.share_enabled.isChecked():
            try:
                check_url(self.webhook_url.text())
            except ShareError as e:
                self.tabs.setCurrentIndex(1)
                self.error.setText(str(e))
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
            show_keys=self.show_keys.currentData(),
            show_clicks=self.show_clicks.isChecked(),
            share_enabled=self.share_enabled.isChecked(),
            webhook_url=self.webhook_url.text().strip(),
            webhook_token=self.webhook_token.text().strip(),
            share_auto=self.share_auto.isChecked(),
        )
        self.accept()
