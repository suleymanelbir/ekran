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
from ekran.share import SHARE_TARGETS, ShareError
from ekran.ui import theme
from ekran.ui.hotkey import parse_hotkey
from ekran.ui.share import TestJob

AUDIO_LABELS = {
    "system": "Sistem sesi",
    "mic": "Mikrofon",
    "both": "Sistem sesi + mikrofon",
    "none": "Ses yok",
}
COUNTDOWN_LABELS = {"0": "Yok, hemen başla", "3": "3 saniye", "5": "5 saniye", "10": "10 saniye"}
FPS_LABELS = {
    "auto": "Otomatik (önerilen)",
    "15": "15 kare/sn (eski bilgisayarlar)",
    "30": "30 kare/sn",
    "60": "60 kare/sn (güçlü ekran kartı)",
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
        self.autostart_wanted: bool | None = None  # None: değiştirme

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
        gen.addWidget(self._section("KAYIT YERİ VE ADI"))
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
        nrow = QHBoxLayout()
        nrow.addWidget(QLabel("Dosya adı"))
        self.name_template = QLineEdit(self.draft.name_template)
        self.name_template.setMaxLength(120)
        self.name_template.setToolTip(
            "Kullanılabilen alanlar: {tarih} 2026-12-14, {saat} 10-30-05, {yil}, {ay}, {gun}.\n"
            "Aynı adda dosya varsa sonuna _2, _3 eklenir.")
        self.name_template.textChanged.connect(self._update_name_preview)
        nrow.addWidget(self.name_template, 1)
        gen.addLayout(nrow)
        self.name_preview = QLabel()
        self.name_preview.setObjectName("dim")
        gen.addWidget(self.name_preview)
        self.ask_name = QCheckBox("Kayıt bitince ad sor")
        self.ask_name.setToolTip("Kayıt bitince açılan kartta ad kutusu hazır gelir; Enter kaydeder, Esc geçer.")
        self.ask_name.setChecked(self.draft.ask_name)
        gen.addWidget(self.ask_name)
        self._update_name_preview()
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
        frow = QHBoxLayout()
        frow.addWidget(QLabel("Kare hızı"))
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
            self.gif_fps.addItem(f"{v} kare/sn", v)
        self.gif_fps.setCurrentIndex(max(0, self.gif_fps.findData(self.draft.gif_fps)))
        self.gif_fps.setToolTip("Az kare: küçük dosya; çok kare: akıcı ama büyük GIF")
        self.gif_width = QComboBox()
        for v in GIF_WIDTH_CHOICES:
            self.gif_width.addItem(f"en fazla {v} px", v)
        self.gif_width.setCurrentIndex(max(0, self.gif_width.findData(self.draft.gif_width)))
        self.gif_width.setToolTip("GIF genişliği; daha küçük video büyütülmez")
        grow.addWidget(self.gif_fps, 1)
        grow.addWidget(self.gif_width, 1)
        gen.addLayout(grow)
        crow = QHBoxLayout()
        crow.addWidget(QLabel("Geri sayım"))
        self.countdown = QComboBox()
        for key, label in COUNTDOWN_LABELS.items():
            self.countdown.addItem(label, key)
        self.countdown.setCurrentIndex(max(0, self.countdown.findData(self.draft.countdown)))
        self.countdown.setToolTip("Kayıt başlamadan önce ekranda 3-2-1; tıklamak ya da kısayol iptal eder.")
        crow.addWidget(self.countdown, 1)
        gen.addLayout(crow)
        gen.addSpacing(12)

        # kısayollar
        gen.addWidget(self._section("KISAYOLLAR"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        self.hk_full = HotkeyButton(self.draft.hotkey)
        self.hk_region = HotkeyButton(self.draft.region_hotkey)
        self.hk_window = HotkeyButton(self.draft.window_hotkey)
        self.hk_shot = HotkeyButton(self.draft.shot_hotkey)
        self.hk_pause = HotkeyButton(self.draft.pause_hotkey)
        for i, (label, btn) in enumerate(
            (("Tam ekran kaydı başlat / durdur", self.hk_full),
             ("Alan seçip kaydet", self.hk_region),
             ("Pencere seçip kaydet", self.hk_window),
             ("Ekran görüntüsü al (alan seç)", self.hk_shot),
             ("Kaydı duraklat / sürdür", self.hk_pause))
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
        self.show_cursor = QCheckBox("Fare imlecini göster")
        self.show_cursor.setChecked(self.draft.show_cursor)
        gen.addWidget(self.show_cursor)
        gen.addSpacing(12)

        # başlangıç
        gen.addWidget(self._section("BAŞLANGIÇ"))
        self.autostart = QCheckBox("Windows açılınca başlat")
        self.autostart.setChecked(autostart.is_enabled())
        if not autostart.available():
            self.autostart.setEnabled(False)
            self.autostart.setToolTip("Yalnız kurulu ya da taşınabilir pakette (ekran.exe) kullanılabilir.")
        gen.addWidget(self.autostart)
        self.update_check = QCheckBox("Yeni sürüm çıkınca haber ver")
        self.update_check.setToolTip(
            "Günde en fazla bir kez GitHub'a son sürümün numarasını sorar; başka hiçbir bilgi gönderilmez. "
            "Uygulama kendini güncellemez, yalnız indirme sayfasını gösterir.")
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
        self.tabs.addTab(scroll, "Genel")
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
        intro = QLabel("Kayıt bittiğinde videoyu bir yere gönder. Varsayılan kapalı; "
                       "açmadıkça hiçbir şey gönderilmez.")
        intro.setObjectName("dim")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        lay.addSpacing(6)

        self.share_enabled = QCheckBox("Paylaşımı aç")
        self.share_enabled.setChecked(self.draft.share_enabled)
        self.share_enabled.toggled.connect(self._update_share_state)
        lay.addWidget(self.share_enabled)
        lay.addSpacing(6)

        trow = QHBoxLayout()
        trow.addWidget(QLabel("Hedef"))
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

        self.share_auto = QCheckBox("Kayıt bitince sormadan gönder")
        self.share_auto.setChecked(self.draft.share_auto)
        self.share_auto.setToolTip("Kapalıyken bitti bildiriminde Gönder düğmesi çıkar.")
        lay.addWidget(self.share_auto)
        lay.addSpacing(6)

        row = QHBoxLayout()
        self.test_btn = QPushButton("Bağlantıyı dene")
        self.test_btn.setIcon(theme.glyph("send"))
        self.test_btn.setToolTip("Hiçbir dosya yazmadan bağlantıyı sınar")
        self.test_btn.clicked.connect(self._test_share)
        row.addWidget(self.test_btn)
        self.test_result = QLabel("")
        self.test_result.setObjectName("dim")
        self.test_result.setWordWrap(True)
        row.addWidget(self.test_result, 1)
        lay.addLayout(row)
        secret = QLabel("Belirteç ve gizli anahtar ayarlar.json dosyasında Windows hesabına bağlı olarak şifreli saklanır.")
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
        self.webhook_url = self._field(g, 0, "Adres", d.webhook_url, "https://n8n.ornek.com/webhook/ekran")
        self.webhook_token = self._field(g, 1, "Belirteç", d.webhook_token,
                                         "isteğe bağlı; tek kelimeyse Bearer eklenir", secret=True)
        hint = QLabel("Video multipart/form-data ile <b>data</b> alanında gider. Yanıtta "
                      '{"url": …} dönerse bağlantı bildirimde kopyalanabilir.')
        hint.setObjectName("dim")
        hint.setWordWrap(True)
        g.addWidget(hint, 2, 0, 1, 2)
        return w

    def _s3_form(self) -> QWidget:
        w, g = self._form()
        d = self.draft
        self.s3_endpoint = self._field(g, 0, "Uç nokta", d.s3_endpoint, "https://minio.ornek.com")
        self.s3_bucket = self._field(g, 1, "Kova", d.s3_bucket, "videolar")
        self.s3_access_key = self._field(g, 2, "Erişim anahtarı", d.s3_access_key)
        self.s3_secret_key = self._field(g, 3, "Gizli anahtar", d.s3_secret_key, secret=True)
        self.s3_region = self._field(g, 4, "Bölge", d.s3_region, "us-east-1")
        self.s3_prefix = self._field(g, 5, "Klasör öneki", d.s3_prefix, "isteğe bağlı, ör. ekran/")
        self.s3_public_url = self._field(g, 6, "Genel adres", d.s3_public_url,
                                         "isteğe bağlı; boşsa 7 gün geçerli imzalı bağlantı")
        return w

    def _sftp_form(self) -> QWidget:
        w, g = self._form()
        d = self.draft
        self.sftp_host = self._field(g, 0, "Sunucu", d.sftp_host, "sunucu.ornek.com")
        self.sftp_port = self._field(g, 1, "Port", d.sftp_port, "22")
        self.sftp_user = self._field(g, 2, "Kullanıcı", d.sftp_user)
        self.sftp_dir = self._field(g, 3, "Uzak klasör", d.sftp_dir, "isteğe bağlı, ör. /srv/videolar")
        self.sftp_key = self._field(g, 4, "Özel anahtar", d.sftp_key,
                                    "isteğe bağlı; boşsa ssh-agent / ~/.ssh anahtarları")
        self.sftp_public_url = self._field(g, 5, "Genel adres", d.sftp_public_url,
                                           "isteğe bağlı, ör. https://ornek.com/videolar")
        hint = QLabel("Windows'un OpenSSH istemcisi (scp) kullanılır. Yalnız anahtarla giriş: "
                      "parola sorulmaz ve saklanmaz.")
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
        self._set_test_result("Deneniyor…", ok=None)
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

    def _update_name_preview(self) -> None:
        problem = naming.check_template(self.name_template.text())
        if problem:
            self.name_preview.setText(problem)
            self.name_preview.setStyleSheet(f"color: {theme.RECORD};")
        else:
            self.name_preview.setText(
                "Örnek: " + naming.stem_for(self.name_template.text()) + ".mp4"
                "   ·   alanlar: {tarih} {saat} {yil} {ay} {gun}")
            self.name_preview.setStyleSheet("")

    def _validate(self) -> bool:
        problem = naming.check_template(self.name_template.text())
        if problem:
            self.tabs.setCurrentIndex(0)
            self.error.setText(problem)
            return False
        keys = [b.value.lower() for b in self.hotkey_buttons]
        if len(set(keys)) != len(keys):
            self.error.setText("Kısayollar birbirinden farklı olmalı.")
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
        return (self.hk_full, self.hk_region, self.hk_window, self.hk_shot, self.hk_pause)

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
            quality=self.selected_quality(),
            hotkey=self.hk_full.value,
            region_hotkey=self.hk_region.value,
            window_hotkey=self.hk_window.value,
            shot_hotkey=self.hk_shot.value,
            pause_hotkey=self.hk_pause.value,
            audio=self.audio.currentData() if self.audio.currentData() in AUDIO_MODES else "system",
            show_keys=self.show_keys.currentData(),
            show_clicks=self.show_clicks.isChecked(),
            show_cursor=self.show_cursor.isChecked(),
            update_check=self.update_check.isChecked(),
            fps=self.fps.currentData() or "auto",
            countdown=self.countdown.currentData() or "0",
            gif_fps=self.gif_fps.currentData() or "10",
            gif_width=self.gif_width.currentData() or "960",
        )
        self.autostart_wanted = self.autostart.isChecked() if self.autostart.isEnabled() else None
        self.accept()
