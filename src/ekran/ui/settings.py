"""Ayarlar penceresi: Genel (klasör, kalite, kısayollar, ses) ve Paylaşım (webhook, MinIO/S3, SFTP)."""

from __future__ import annotations

import dataclasses
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ekran import autostart, naming, share
from ekran.config import AUDIO_MODES, GIF_FPS_CHOICES, GIF_WIDTH_CHOICES, Settings
from ekran.i18n import t
from ekran.share import SHARE_TARGETS, ShareError
from ekran.ui import theme
from ekran.ui.hotkey import parse_hotkey
from ekran.ui.share import TestJob

AUDIO_LABELS = {
    "system": t("Sistem sesi", "System audio"),
    "mic": t("Mikrofon", "Microphone"),
    "both": t("Sistem sesi + mikrofon", "System audio + microphone"),
    "none": t("Ses yok", "No audio"),
}
COUNTDOWN_LABELS = {
    "0": t("Yok, hemen başla", "None, start right away"),
    "3": t("3 saniye", "3 seconds"),
    "5": t("5 saniye", "5 seconds"),
    "10": t("10 saniye", "10 seconds"),
}
FPS_LABELS = {
    "auto": t("Otomatik (önerilen)", "Automatic (recommended)"),
    "15": t("15 kare/sn (eski bilgisayarlar)", "15 fps (older computers)"),
    "30": t("30 kare/sn", "30 fps"),
    "60": t("60 kare/sn (güçlü ekran kartı)", "60 fps (powerful graphics card)"),
}
KEY_LABELS = {
    "off": t("Gösterme", "Don't show"),
    "shortcuts": t("Yalnız kısayollar (Ctrl+C, Enter, Esc…)", "Shortcuts only (Ctrl+C, Enter, Esc…)"),
    "all": t("Tüm tuşlar", "All keys"),
}
KEY_HINTS = {
    "off": "",
    "shortcuts": t("Düz yazılan harfler gösterilmez; parola gibi yazılar videoya girmez.",
                   "Plain typing isn't shown, so things like passwords stay out of the video."),
    "all": t("Dikkat: yazdığın her şey (parolalar dahil) videoda görünür.",
             "Warning: everything you type (including passwords) will appear in the video."),
}
QUALITY_LABELS = {"low": t("Düşük", "Low"), "medium": t("Orta", "Medium"), "high": t("Yüksek", "High")}
QUALITY_HINTS = {
    "low": t("Küçük dosya; ince yazılar biraz bulanıklaşabilir.", "Small file; fine text may look a bit blurry."),
    "medium": t("Önerilen: net görüntü, makul dosya boyutu.", "Recommended: sharp image, reasonable file size."),
    "high": t("En net görüntü; dosya yaklaşık 2 kat büyük.", "Sharpest image; file is about twice as large."),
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
            self.setText(t("Tuşlara bas…  (Esc: vazgeç)", "Press keys…  (Esc: cancel)"))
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
            self.problem.emit(t("Bu tuş kullanılamaz; harf, rakam ya da F1-F24 seç.",
                                 "This key can't be used; choose a letter, digit or F1-F24."))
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

    def __init__(self, settings: Settings, has_mic: bool | None = None, parent: QWidget | None = None,
                 cameras: tuple[str, ...] | None = None):
        super().__init__(parent)
        self.setObjectName("settings")
        self.setWindowTitle(t("ekran - Ayarlar", "ekran - Settings"))
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setStyleSheet(theme.STYLE + theme.checkbox_style())
        self.setMinimumWidth(500)
        self.draft = dataclasses.replace(settings)
        self.result_settings: Settings | None = None
        self.autostart_wanted: bool | None = None  # None: değiştirme

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(6)

        title = QLabel(t("Ayarlar", "Settings"))
        title.setFont(theme.font(14, bold=True))
        root.addWidget(title)
        root.addSpacing(8)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        general = QWidget()
        gen = QVBoxLayout(general)
        gen.setContentsMargins(0, 14, 0, 0)
        gen.setSpacing(6)

        # dil: iki dilde yazılı, hangi dilde açılırsa açılsın bulunabilsin
        lrow = QHBoxLayout()
        lrow.addWidget(QLabel("Dil / Language"))
        self.language = QComboBox()
        for key, label in (("auto", t("Windows'un dili", "Windows language")),
                           ("tr", "Türkçe"), ("en", "English")):
            self.language.addItem(label, key)
        self.language.setCurrentIndex(max(0, self.language.findData(self.draft.language)))
        lrow.addWidget(self.language, 1)
        gen.addLayout(lrow)
        lang_hint = QLabel(t("Dil değişikliği uygulama yeniden başlatılınca geçerli olur.",
                             "Language change takes effect after restarting the app."))
        lang_hint.setObjectName("dim")
        lang_hint.setWordWrap(True)
        gen.addWidget(lang_hint)
        gen.addSpacing(12)

        # kayıt klasörü
        gen.addWidget(self._section(t("KAYIT YERİ VE ADI", "SAVE LOCATION AND NAME")))
        row = QHBoxLayout()
        self.folder = QLineEdit(str(self.draft.output_dir))
        self.folder.setReadOnly(True)
        self.folder.setFocusPolicy(Qt.NoFocus)
        self.folder.setToolTip(str(self.draft.output_dir))
        btn_folder = QPushButton(t("Değiştir…", "Change…"))
        btn_folder.setIcon(theme.glyph("folder"))
        btn_folder.clicked.connect(self._choose_folder)
        row.addWidget(self.folder, 1)
        row.addWidget(btn_folder)
        gen.addLayout(row)
        nrow = QHBoxLayout()
        nrow.addWidget(QLabel(t("Dosya adı", "File name")))
        self.name_template = QLineEdit(self.draft.name_template)
        self.name_template.setMaxLength(120)
        self.name_template.setToolTip(
            t("Kullanılabilen alanlar: {tarih} 2026-12-14, {saat} 10-30-05, {yil}, {ay}, {gun}.\n"
              "Aynı adda dosya varsa sonuna _2, _3 eklenir.",
              "Available fields: {tarih} 2026-12-14, {saat} 10-30-05, {yil}, {ay}, {gun}.\n"
              "If a file with the same name exists, _2, _3 is appended."))
        self.name_template.textChanged.connect(self._update_name_preview)
        nrow.addWidget(self.name_template, 1)
        gen.addLayout(nrow)
        self.name_preview = QLabel()
        self.name_preview.setObjectName("dim")
        gen.addWidget(self.name_preview)
        self.ask_name = QCheckBox(t("Kayıt bitince ad sor", "Ask for a name after recording"))
        self.ask_name.setToolTip(t("Kayıt bitince açılan kartta ad kutusu hazır gelir; Enter kaydeder, Esc geçer.",
                                      "The card shown after recording opens with a name box; Enter saves, Esc skips."))
        self.ask_name.setChecked(self.draft.ask_name)
        gen.addWidget(self.ask_name)
        self.click_records = QCheckBox(t("Tepsi simgesine tek tıkla kaydı başlat/durdur",
                                         "Start/stop recording with a single click on the tray icon"))
        self.click_records.setToolTip(t("Kapalıyken sol tık menüyü açar; kayıt menüden ya da kısayolla başlar.",
                                        "When off, left click opens the menu; start from the menu or the hotkey."))
        self.click_records.setChecked(self.draft.click_records)
        gen.addWidget(self.click_records)
        self._update_name_preview()
        gen.addSpacing(12)

        # kalite
        gen.addWidget(self._section(t("KALİTE", "QUALITY")))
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
        frow = QHBoxLayout()
        frow.addWidget(QLabel(t("Kare hızı", "Frame rate")))
        self.fps = QComboBox()
        for key, label in FPS_LABELS.items():
            self.fps.addItem(label, key)
        self.fps.setCurrentIndex(max(0, self.fps.findData(self.draft.fps)))
        frow.addWidget(self.fps, 1)
        gen.addLayout(frow)
        grow = QHBoxLayout()
        grow.addWidget(QLabel("GIF"))
        self.gif_fps = QComboBox()
        for v in GIF_FPS_CHOICES:
            self.gif_fps.addItem(t(f"{v} kare/sn", f"{v} fps"), v)
        self.gif_fps.setCurrentIndex(max(0, self.gif_fps.findData(self.draft.gif_fps)))
        self.gif_fps.setToolTip(t("Az kare: küçük dosya; çok kare: akıcı ama büyük GIF",
                                         "Fewer frames: smaller file; more frames: smoother but larger GIF"))
        self.gif_width = QComboBox()
        for v in GIF_WIDTH_CHOICES:
            self.gif_width.addItem(t(f"en fazla {v} px", f"up to {v} px"), v)
        self.gif_width.setCurrentIndex(max(0, self.gif_width.findData(self.draft.gif_width)))
        self.gif_width.setToolTip(t("GIF genişliği; daha küçük video büyütülmez", "GIF width; smaller videos aren't enlarged"))
        grow.addWidget(self.gif_fps, 1)
        grow.addWidget(self.gif_width, 1)
        gen.addLayout(grow)
        crow = QHBoxLayout()
        crow.addWidget(QLabel(t("Geri sayım", "Countdown")))
        self.countdown = QComboBox()
        for key, label in COUNTDOWN_LABELS.items():
            self.countdown.addItem(label, key)
        self.countdown.setCurrentIndex(max(0, self.countdown.findData(self.draft.countdown)))
        self.countdown.setToolTip(t("Kayıt başlamadan önce ekranda 3-2-1; tıklamak ya da kısayol iptal eder.",
                                        "Shows 3-2-1 on screen before recording; click or press the shortcut to cancel."))
        crow.addWidget(self.countdown, 1)
        gen.addLayout(crow)
        gen.addSpacing(12)

        # kısayollar
        gen.addWidget(self._section(t("KISAYOLLAR", "SHORTCUTS")))
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        self.hk_full = HotkeyButton(self.draft.hotkey)
        self.hk_region = HotkeyButton(self.draft.region_hotkey)
        self.hk_window = HotkeyButton(self.draft.window_hotkey)
        self.hk_shot = HotkeyButton(self.draft.shot_hotkey)
        self.hk_pause = HotkeyButton(self.draft.pause_hotkey)
        self.hk_draw = HotkeyButton(self.draft.draw_hotkey)
        for i, (label, btn) in enumerate(
            ((t("Tam ekran kaydı başlat / durdur", "Start / stop full-screen recording"), self.hk_full),
             (t("Alan seçip kaydet", "Select an area and record"), self.hk_region),
             (t("Pencere seçip kaydet", "Select a window and record"), self.hk_window),
             (t("Ekran görüntüsü al (alan seç)", "Take a screenshot (select area)"), self.hk_shot),
             (t("Kaydı duraklat / sürdür", "Pause / resume recording"), self.hk_pause),
             (t("Kayıtta ekrana çiz", "Draw on screen while recording"), self.hk_draw))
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
        gen.addWidget(self._section(t("SES", "AUDIO")))
        self.audio = QComboBox()
        for mode in ("system", "mic", "both", "none"):
            label = AUDIO_LABELS[mode]
            if has_mic is False and mode in ("mic", "both"):
                label += t("  (mikrofon bulunamadı)", "  (no microphone found)")
            self.audio.addItem(label, mode)
        self.audio.setCurrentIndex(self.audio.findData(self.draft.audio))
        gen.addWidget(self.audio)
        gen.addSpacing(12)

        # tuş ve tıklama gösterimi
        gen.addWidget(self._section(t("KAYITTA GÖSTER", "SHOW IN RECORDING")))
        krow = QHBoxLayout()
        krow.addWidget(QLabel(t("Tuşlar", "Keys")))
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
        self.show_clicks = QCheckBox(t("Fare tıklamalarını göster", "Show mouse clicks"))
        self.show_clicks.setChecked(self.draft.show_clicks)
        gen.addWidget(self.show_clicks)
        self.record_steps = QCheckBox(t("Rehber için adımları kaydet", "Record steps for a guide"))
        self.record_steps.setToolTip(t(
            "Tıklamaları ve kısayolları videonun yanına yazar; kayıt kartındaki \"Rehber\" ile "
            "adım adım, ekran görüntülü bir rehber çıkar. Düz yazılan metin kaydedilmez.",
            "Saves clicks and shortcuts next to the video; \"Guide\" on the recording card then "
            "makes a step-by-step guide with screenshots. Typed text is never saved."))
        self.record_steps.setChecked(self.draft.record_steps)
        gen.addWidget(self.record_steps)
        self._build_speech(gen)
        self.show_cursor = QCheckBox(t("Fare imlecini göster", "Show mouse cursor"))
        self.show_cursor.setChecked(self.draft.show_cursor)
        gen.addWidget(self.show_cursor)
        crow = QHBoxLayout()
        crow.addWidget(QLabel(t("Kamera", "Camera")))
        self.camera = QComboBox()
        self.camera.setToolTip(t(
            "Kaydedilen alanın köşesinde yuvarlak kamera görüntüsü (videoya girer). Kayıt sırasında "
            "sürükleyerek taşı, tekerlekle boyutlandır, çift tıklayıp köşe değiştir.",
            "A round camera view in the corner of the recorded area (it goes into the video). While "
            "recording: drag to move, wheel to resize, double-click to change corner."))
        self.camera.addItem(t("Kapalı", "Off"), "")
        names = list(cameras or ())
        if self.draft.camera not in ("", "auto") and self.draft.camera not in names:
            names.append(self.draft.camera)  # takılı değil ama seçili kalsın
        self.camera.addItem(t("İlk bulunan kamera", "First camera found"), "auto")
        for name in names:
            self.camera.addItem(name, name)
        if cameras is not None and not cameras:
            self.camera.setItemText(1, t("İlk bulunan kamera  (kamera bulunamadı)",
                                         "First camera found  (no camera found)"))
        self.camera.setCurrentIndex(max(0, self.camera.findData(self.draft.camera)))
        crow.addWidget(self.camera, 1)
        self.camera_size = QComboBox()
        for key, label in (("small", t("Küçük", "Small")), ("medium", t("Orta", "Medium")),
                           ("large", t("Büyük", "Large"))):
            self.camera_size.addItem(label, key)
        self.camera_size.setCurrentIndex(max(0, self.camera_size.findData(self.draft.camera_size)))
        crow.addWidget(self.camera_size)
        gen.addLayout(crow)
        gen.addSpacing(12)

        # başlangıç
        gen.addWidget(self._section(t("BAŞLANGIÇ", "STARTUP")))
        self.autostart = QCheckBox(t("Windows açılınca başlat", "Start with Windows"))
        self.autostart.setChecked(autostart.is_enabled())
        if not autostart.available():
            self.autostart.setEnabled(False)
            self.autostart.setToolTip(t("Yalnız kurulu ya da taşınabilir pakette (ekran.exe) kullanılabilir.",
                                          "Only available in the installed or portable package (ekran.exe)."))
        gen.addWidget(self.autostart)
        self.update_check = QCheckBox(t("Yeni sürüm çıkınca haber ver", "Notify me when a new version is out"))
        self.update_check.setToolTip(
            t("Günde en fazla bir kez GitHub'a son sürümün numarasını sorar; başka hiçbir bilgi gönderilmez. "
              "Uygulama kendini güncellemez, yalnız indirme sayfasını gösterir.",
              "Asks GitHub for the latest version number at most once a day; nothing else is sent. "
              "The app doesn't update itself, it only shows the download page."))
        self.update_check.setChecked(self.draft.update_check)
        gen.addWidget(self.update_check)
        self._update_key_hint()
        gen.addStretch(1)
        # Genel sekmesi uzun: küçük ekranlarda (768/900 px) kaydırılabilsin
        general.setObjectName("generalPage")
        general.setStyleSheet("QWidget#generalPage { background: transparent; }")
        scroll = QScrollArea()
        scroll.setWidget(general)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { background: transparent; }")
        scroll.viewport().setAutoFillBackground(False)
        screen = QGuiApplication.primaryScreen()
        room = screen.availableGeometry().height() - 260 if screen else 600
        scroll.setMinimumHeight(max(300, min(general.sizeHint().height(), room)))
        self.general_scroll = scroll
        self.tabs.addTab(scroll, t("Genel", "General"))
        self.tabs.addTab(self._share_page(), t("Paylaşım", "Sharing"))
        root.addWidget(self.tabs)

        root.addSpacing(10)
        self.error = QLabel("")
        self.error.setObjectName("error")
        self.error.setWordWrap(True)
        root.addWidget(self.error)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton(t("İptal", "Cancel"))
        cancel.clicked.connect(self.reject)
        self.save_btn = QPushButton(t("Kaydet", "Save"))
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
        intro = QLabel(t("Kayıt bittiğinde videoyu bir yere gönder. Varsayılan kapalı; "
                         "açmadıkça hiçbir şey gönderilmez.",
                         "Send the video somewhere when recording ends. Off by default; "
                         "nothing is sent unless you turn it on."))
        intro.setObjectName("dim")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        lay.addSpacing(6)

        self.share_enabled = QCheckBox(t("Paylaşımı aç", "Enable sharing"))
        self.share_enabled.setChecked(self.draft.share_enabled)
        self.share_enabled.toggled.connect(self._update_share_state)
        lay.addWidget(self.share_enabled)
        lay.addSpacing(6)

        trow = QHBoxLayout()
        trow.addWidget(QLabel(t("Hedef", "Destination")))
        self.share_target = QComboBox()
        for key, label in SHARE_TARGETS.items():
            self.share_target.addItem(label, key)
        self.share_target.setCurrentIndex(max(0, self.share_target.findData(self.draft.share_target)))
        trow.addWidget(self.share_target, 1)
        lay.addLayout(trow)
        lay.addSpacing(4)

        self.share_stack = QStackedWidget()
        self.share_stack.addWidget(self._webhook_form())
        self.share_stack.addWidget(self._s3_form())
        self.share_stack.addWidget(self._sftp_form())
        self.share_target.currentIndexChanged.connect(self._on_target_changed)
        lay.addWidget(self.share_stack)

        self.share_auto = QCheckBox(t("Kayıt bitince sormadan gönder", "Send automatically after recording"))
        self.share_auto.setChecked(self.draft.share_auto)
        self.share_auto.setToolTip(t("Kapalıyken bitti bildiriminde Gönder düğmesi çıkar.",
                                         "When off, the finished notification shows a Send button."))
        lay.addWidget(self.share_auto)
        lay.addSpacing(6)

        row = QHBoxLayout()
        self.test_btn = QPushButton(t("Bağlantıyı dene", "Test connection"))
        self.test_btn.setIcon(theme.glyph("send"))
        self.test_btn.setToolTip(t("Hiçbir dosya yazmadan bağlantıyı sınar", "Tests the connection without writing any file"))
        self.test_btn.clicked.connect(self._test_share)
        row.addWidget(self.test_btn)
        self.test_result = QLabel("")
        self.test_result.setObjectName("dim")
        self.test_result.setWordWrap(True)
        row.addWidget(self.test_result, 1)
        lay.addLayout(row)
        secret = QLabel(t("Belirteç ve gizli anahtar ayarlar.json dosyasında Windows hesabına bağlı olarak şifreli saklanır.",
                          "The token and secret key are stored encrypted in ayarlar.json, tied to your Windows account."))
        secret.setObjectName("dim")
        secret.setWordWrap(True)
        lay.addWidget(secret)
        lay.addStretch(1)
        self._test_job: TestJob | None = None
        self._on_target_changed()
        return page

    @staticmethod
    def _form() -> tuple[QWidget, QGridLayout]:
        w = QWidget()
        g = QGridLayout(w)
        g.setContentsMargins(0, 4, 0, 4)
        g.setHorizontalSpacing(10)
        g.setVerticalSpacing(6)
        g.setColumnStretch(1, 1)
        return w, g

    def _field(self, g: QGridLayout, row: int, label: str, value: str, placeholder: str = "",
               secret: bool = False) -> QLineEdit:
        g.addWidget(QLabel(label), row, 0)
        e = QLineEdit(value)
        e.setPlaceholderText(placeholder)
        if secret:
            e.setEchoMode(QLineEdit.Password)
        e.textChanged.connect(lambda *_: self._update_share_state())
        g.addWidget(e, row, 1)
        return e

    def _webhook_form(self) -> QWidget:
        w, g = self._form()
        d = self.draft
        self.webhook_url = self._field(g, 0, t("Adres", "URL"), d.webhook_url, t("https://n8n.ornek.com/webhook/ekran", "https://n8n.example.com/webhook/ekran"))
        self.webhook_token = self._field(g, 1, t("Belirteç", "Token"), d.webhook_token,
                                         t("isteğe bağlı; tek kelimeyse Bearer eklenir",
                                           "optional; Bearer is added if it's a single word"), secret=True)
        hint = QLabel(t("Video multipart/form-data ile <b>data</b> alanında gider. Yanıtta "
                        '{"url": …} dönerse bağlantı bildirimde kopyalanabilir.',
                        "The video is sent as multipart/form-data in the <b>data</b> field. If the response "
                        'returns {"url": …}, the link can be copied from the notification.'))
        hint.setObjectName("dim")
        hint.setWordWrap(True)
        g.addWidget(hint, 2, 0, 1, 2)
        return w

    def _s3_form(self) -> QWidget:
        w, g = self._form()
        d = self.draft
        self.s3_endpoint = self._field(g, 0, t("Uç nokta", "Endpoint"), d.s3_endpoint, t("https://minio.ornek.com", "https://minio.example.com"))
        self.s3_bucket = self._field(g, 1, t("Kova", "Bucket"), d.s3_bucket, t("videolar", "videos"))
        self.s3_access_key = self._field(g, 2, t("Erişim anahtarı", "Access key"), d.s3_access_key)
        self.s3_secret_key = self._field(g, 3, t("Gizli anahtar", "Secret key"), d.s3_secret_key, secret=True)
        self.s3_region = self._field(g, 4, t("Bölge", "Region"), d.s3_region, "us-east-1")
        self.s3_prefix = self._field(g, 5, t("Klasör öneki", "Folder prefix"), d.s3_prefix,
                                     t("isteğe bağlı, ör. ekran/", "optional, e.g. ekran/"))
        self.s3_public_url = self._field(g, 6, t("Genel adres", "Public URL"), d.s3_public_url,
                                         t("isteğe bağlı; boşsa 7 gün geçerli imzalı bağlantı",
                                           "optional; if empty, a signed link valid for 7 days"))
        return w

    def _sftp_form(self) -> QWidget:
        w, g = self._form()
        d = self.draft
        self.sftp_host = self._field(g, 0, t("Sunucu", "Host"), d.sftp_host, t("sunucu.ornek.com", "server.example.com"))
        self.sftp_port = self._field(g, 1, "Port", d.sftp_port, "22")
        self.sftp_user = self._field(g, 2, t("Kullanıcı", "User"), d.sftp_user)
        self.sftp_dir = self._field(g, 3, t("Uzak klasör", "Remote folder"), d.sftp_dir,
                                    t("isteğe bağlı, ör. /srv/videolar", "optional, e.g. /srv/videolar"))
        self.sftp_key = self._field(g, 4, t("Özel anahtar", "Private key"), d.sftp_key,
                                    t("isteğe bağlı; boşsa ssh-agent / ~/.ssh anahtarları",
                                      "optional; if empty, ssh-agent / ~/.ssh keys"))
        self.sftp_public_url = self._field(g, 5, t("Genel adres", "Public URL"), d.sftp_public_url,
                                           t("isteğe bağlı, ör. https://ornek.com/videolar",
                                             "optional, e.g. https://example.com/videos"))
        hint = QLabel(t("Windows'un OpenSSH istemcisi (scp) kullanılır. Yalnız anahtarla giriş: "
                        "parola sorulmaz ve saklanmaz.",
                        "Uses the Windows OpenSSH client (scp). Key-based login only: "
                        "no password is asked for or stored."))
        hint.setObjectName("dim")
        hint.setWordWrap(True)
        g.addWidget(hint, 6, 0, 1, 2)
        return w

    def _on_target_changed(self, *_) -> None:
        self.share_stack.setCurrentIndex(max(0, self.share_target.currentIndex()))
        self.test_result.setText("")
        self._update_share_state()

    def share_draft(self) -> Settings:
        """Paylaşım alanlarıyla güncellenmiş ayar kopyası."""
        port = self.sftp_port.text().strip() or "22"
        return dataclasses.replace(
            self.draft,
            share_enabled=self.share_enabled.isChecked(),
            share_target=self.share_target.currentData() or "webhook",
            share_auto=self.share_auto.isChecked(),
            webhook_url=self.webhook_url.text().strip(),
            webhook_token=self.webhook_token.text().strip(),
            s3_endpoint=self.s3_endpoint.text().strip(),
            s3_bucket=self.s3_bucket.text().strip(),
            s3_access_key=self.s3_access_key.text().strip(),
            s3_secret_key=self.s3_secret_key.text().strip(),
            s3_region=self.s3_region.text().strip() or "us-east-1",
            s3_prefix=self.s3_prefix.text().strip(),
            s3_public_url=self.s3_public_url.text().strip(),
            sftp_host=self.sftp_host.text().strip(),
            sftp_port=port,
            sftp_user=self.sftp_user.text().strip(),
            sftp_dir=self.sftp_dir.text().strip(),
            sftp_key=self.sftp_key.text().strip(),
            sftp_public_url=self.sftp_public_url.text().strip(),
        )

    def _update_share_state(self, *_) -> None:
        if not hasattr(self, "test_btn"):
            return  # sayfa kuruluyor
        on = self.share_enabled.isChecked()
        for w in (self.share_target, self.share_stack, self.share_auto):
            w.setEnabled(on)
        draft = dataclasses.replace(self.share_draft(), share_enabled=True)
        self.test_btn.setEnabled(on and share.ready(draft) and self._test_job is None)

    def _test_share(self) -> None:
        draft = self.share_draft()
        try:
            share.validate(draft)
        except ShareError as e:
            self._set_test_result(str(e), ok=False)
            return
        self._set_test_result(t("Deneniyor…", "Testing…"), ok=None)
        job = self._test_job = TestJob(draft)
        job.done.connect(lambda text: self._on_test_done(text, True))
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

    # --- konuşmayı yazıya dökme -----------------------------------------------------------

    def _build_speech(self, lay) -> None:
        from ekran import transcribe

        box = QWidget()
        col = QVBoxLayout(box)
        col.setContentsMargins(26, 0, 0, 0)  # "adımları kaydet"in altında, içeride
        self.speech = QCheckBox(t("Konuşmayı yazıya dök (adım açıklamalarına)",
                                  "Transcribe speech (into step descriptions)"))
        self.speech.setToolTip(t(
            "Kayıttaki konuşma bu bilgisayarda yazıya dökülür (whisper.cpp); ses hiçbir yere gönderilmez. "
            "Her adımın altına o adımda söylenenler yazılır, rehber klasörüne altyazı (.srt) konur.",
            "Speech in the recording is transcribed on this computer (whisper.cpp); audio is never sent "
            "anywhere. What you said during each step goes under it; subtitles (.srt) go in the guide folder."))
        self.speech.setChecked(self.draft.speech)
        col.addWidget(self.speech)
        row = QHBoxLayout()
        self.speech_model = QComboBox()
        for key, m in transcribe.MODELS.items():
            self.speech_model.addItem(f"{m.label} · {m.megabytes} MB", key)
        self.speech_model.setCurrentIndex(max(0, self.speech_model.findData(self.draft.speech_model)))
        self.speech_language = QComboBox()
        for key, label in (("auto", t("Dil: otomatik", "Language: auto")), ("tr", "Türkçe"), ("en", "English")):
            self.speech_language.addItem(label, key)
        self.speech_language.setCurrentIndex(max(0, self.speech_language.findData(self.draft.speech_language)))
        row.addWidget(self.speech_model, 1)
        row.addWidget(self.speech_language)
        col.addLayout(row)
        srow = QHBoxLayout()
        self.speech_status = QLabel()
        self.speech_status.setObjectName("dim")
        self.speech_status.setWordWrap(True)
        self.speech_download = QPushButton()
        self.speech_download.clicked.connect(self._download_speech_model)
        srow.addWidget(self.speech_status, 1)
        srow.addWidget(self.speech_download)
        col.addLayout(srow)
        lay.addWidget(box)
        self._speech_job = None
        self.record_steps.toggled.connect(self._update_speech)
        self.speech.toggled.connect(self._update_speech)
        self.speech_model.currentIndexChanged.connect(self._update_speech)
        self._update_speech()

    def _update_speech(self) -> None:
        from ekran import transcribe

        steps_on = self.record_steps.isChecked()
        self.speech.setEnabled(steps_on)
        on = steps_on and self.speech.isChecked()
        key = self.speech_model.currentData()
        ready = transcribe.model_ready(key)
        busy = self._speech_job is not None
        for w in (self.speech_model, self.speech_language):
            w.setEnabled(on and not busy)
        self.speech_download.setVisible(on and not ready)
        self.speech_download.setEnabled(not busy)
        self.speech_status.setVisible(on)
        if busy:
            return
        m = transcribe.MODELS[key]
        self.speech_download.setText(t(f"İndir ({m.megabytes} MB)", f"Download ({m.megabytes} MB)"))
        self.speech_status.setText(
            t("Model hazır.", "Model ready.") if ready else
            t("Bir kez indirilmesi gereken bir model dosyası gerekir (Hugging Face'ten).",
              "Needs a model file, downloaded once (from Hugging Face)."))

    def _download_speech_model(self) -> None:
        from ekran import transcribe
        from ekran.ui.jobs import BackgroundJob

        key = self.speech_model.currentData()
        job = BackgroundJob(lambda progress: transcribe.download_model(key, progress),
                            expected=(transcribe.TranscribeError,))
        self._speech_job = job

        def finish(text: str) -> None:
            self._speech_job = None
            self._update_speech()
            if text:
                self.speech_status.setText(text)

        job.progress.connect(lambda pct: self.speech_status.setText(t(f"İndiriliyor… %{pct}", f"Downloading… {pct}%")))
        job.done.connect(lambda _p: finish(""))
        job.failed.connect(finish)
        self._update_speech()
        self.speech_status.setText(t("İndiriliyor…", "Downloading…"))
        job.start()

    def _update_key_hint(self, *_) -> None:
        mode = self.show_keys.currentData()
        self.key_hint.setText(KEY_HINTS.get(mode, ""))
        self.key_hint.setStyleSheet("color: #ff8a8b;" if mode == "all" else "")
        self.key_hint.setVisible(bool(KEY_HINTS.get(mode)))

    def _choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, t("Kayıt klasörünü seç", "Choose recordings folder"), self.folder.text())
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

    def _update_name_preview(self) -> None:
        problem = naming.check_template(self.name_template.text())
        if problem:
            self.name_preview.setText(problem)
            self.name_preview.setStyleSheet(f"color: {theme.RECORD};")
        else:
            self.name_preview.setText(
                t("Örnek: ", "Example: ") + naming.stem_for(self.name_template.text()) + ".mp4"
                + t("   ·   alanlar: {tarih} {saat} {yil} {ay} {gun}", "   ·   fields: {tarih} {saat} {yil} {ay} {gun}"))
            self.name_preview.setStyleSheet("")

    def _validate(self) -> bool:
        problem = naming.check_template(self.name_template.text())
        if problem:
            self.tabs.setCurrentIndex(0)
            self.error.setText(problem)
            return False
        keys = [b.value.lower() for b in self.hotkey_buttons]
        if len(set(keys)) != len(keys):
            self.error.setText(t("Kısayollar birbirinden farklı olmalı.", "Shortcuts must all be different."))
            return False
        if self.share_enabled.isChecked():
            try:
                share.validate(self.share_draft())
            except ShareError as e:
                self.tabs.setCurrentIndex(1)
                self.error.setText(str(e))
                return False
        self.error.setText("")
        return True

    @property
    def hotkey_buttons(self):
        return (self.hk_full, self.hk_region, self.hk_window, self.hk_shot, self.hk_pause, self.hk_draw)

    def selected_quality(self) -> str:
        return next(k for k, b in self.quality_buttons.items() if b.isChecked())

    def _save(self) -> None:
        if not self._validate():
            return
        self.result_settings = dataclasses.replace(
            self.share_draft(),
            output_dir=Path(self.folder.text()),
            name_template=self.name_template.text().strip(),
            ask_name=self.ask_name.isChecked(),
            click_records=self.click_records.isChecked(),
            quality=self.selected_quality(),
            hotkey=self.hk_full.value,
            region_hotkey=self.hk_region.value,
            window_hotkey=self.hk_window.value,
            shot_hotkey=self.hk_shot.value,
            pause_hotkey=self.hk_pause.value,
            draw_hotkey=self.hk_draw.value,
            audio=self.audio.currentData() if self.audio.currentData() in AUDIO_MODES else "system",
            show_keys=self.show_keys.currentData(),
            show_clicks=self.show_clicks.isChecked(),
            record_steps=self.record_steps.isChecked(),
            speech=self.speech.isChecked(),
            speech_model=self.speech_model.currentData(),
            speech_language=self.speech_language.currentData(),
            camera=self.camera.currentData(),
            camera_size=self.camera_size.currentData(),
            show_cursor=self.show_cursor.isChecked(),
            update_check=self.update_check.isChecked(),
            fps=self.fps.currentData() or "auto",
            countdown=self.countdown.currentData() or "0",
            gif_fps=self.gif_fps.currentData() or "10",
            gif_width=self.gif_width.currentData() or "960",
            language=self.language.currentData() or "auto",
        )
        self.autostart_wanted = self.autostart.isChecked() if self.autostart.isEnabled() else None
        self.accept()
