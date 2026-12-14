"""Kayıt bitti bildirimi: sağ altta beliren kart.

[✓] Kayıt kaydedildi                         ×
    ekran_2026-12-13_21-04-10.mp4
    0:10 · 1,2 MB
    [Klasörü aç]  [Kopyala]  [Gönder]
    GIF yap · Bulanıklaştır
    Gönderiliyor… %42

Dosya adına tıklamak videoyu açar. Fare üstündeyken ve gönderim sürerken kapanmaz.
"Gönder" yalnız paylaşım (webhook) ayarlanmışsa görünür.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import ClassVar

from PySide6.QtCore import QMimeData, QPropertyAnimation, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from ekran import convert, naming, steps
from ekran.i18n import t
from ekran.ui import theme
from ekran.ui.overlay import format_elapsed

AUTO_CLOSE_MS = 8000


def file_mime(path: Path) -> QMimeData:
    """Dosyayı panoya 'dosya' olarak koy: Gezgin'e, sohbet uygulamalarına yapıştırılabilir."""
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(str(path))])
    return data


def human_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            text = f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
            return text.replace(".", ",")
        n /= 1024
    return f"{n} B"


def reveal_in_explorer(path: Path) -> None:
    if sys.platform == "win32":
        # Tek dize: Gezgin'in /select, sözdizimi tırnakları böyle bekliyor
        subprocess.Popen(f'explorer /select,"{path}"')
    else:
        subprocess.Popen(["xdg-open", str(path.parent)])


def open_file(path: Path) -> None:
    if sys.platform == "win32":
        os.startfile(path)
    else:
        subprocess.Popen(["xdg-open", str(path)])


class StatusLine(QLabel):
    """Bildirimde bir işin (gönderim, GIF…) durum satırı."""

    COLORS: ClassVar[dict[str, str | None]] = {"busy": None, "ok": theme.SUCCESS, "error": "#ff8a8b"}

    def __init__(self):
        super().__init__("")
        self.setObjectName("dim")
        self.setWordWrap(True)
        self.setMaximumWidth(360)
        self.hide()
        self.state: str | None = None

    def set(self, text: str, state: str) -> None:
        self.state = state
        color = self.COLORS[state]
        self.setStyleSheet(f"color: {color};" if color else "")
        self.setText(text)


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _link(text: str) -> str:
    return f'<a href="#" style="color:{theme.ACCENT_HOVER}">{text}</a>'


class NameEdit(QLineEdit):
    """Ad kutusu: Enter kaydeder, Esc vazgeçer."""

    cancelled = Signal()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.cancelled.emit()
            e.accept()
            return
        super().keyPressEvent(e)


class DoneToast(theme.FloatingCard):
    share_requested = Signal()
    gif_requested = Signal()
    blur_requested = Signal()
    trim_requested = Signal()
    guide_requested = Signal()
    renamed = Signal(object)  # yeni Path

    def __init__(self, path: Path, duration: float | None, can_share: bool = False,
                 can_blur: bool = False, title: str | None = None, gif_fps: int = 10):
        super().__init__()
        if title is None:
            title = t("Kayıt kaydedildi", "Recording saved")
        self.path = path
        self.duration = duration
        self.gif_fps = gif_fps
        self._gif_confirmed = False
        self.link: str | None = None
        self.gif_path: Path | None = None
        self.guide_path: Path | None = None
        self.setAttribute(Qt.WA_DeleteOnClose)

        root = QHBoxLayout(self.card)
        root.setContentsMargins(14, 12, 10, 14)
        root.setSpacing(12)

        check = QLabel()
        check.setPixmap(theme.glyph("check", theme.SUCCESS, 22).pixmap(22, 22))
        check.setAlignment(Qt.AlignTop)
        root.addWidget(check)

        col = QVBoxLayout()
        col.setSpacing(3)
        head = QHBoxLayout()
        heading = QLabel(title)
        heading.setObjectName("title")
        head.addWidget(heading)
        head.addStretch()
        close = QPushButton("✕")
        close.setObjectName("close")
        close.setCursor(Qt.PointingHandCursor)
        close.clicked.connect(self.close)
        head.addWidget(close)
        col.addLayout(head)

        self.name_label = QLabel()
        self.name_label.setToolTip(t("Videoyu aç", "Open video"))
        self.name_label.setCursor(Qt.PointingHandCursor)
        self.name_label.linkActivated.connect(lambda _: (open_file(self.path), self.close()))
        self._set_name_label()
        col.addWidget(self.name_label)

        # yeniden adlandırma kutusu (gizli): [ad][.mp4][Kaydet]
        self.name_row = QWidget()
        nrow = QHBoxLayout(self.name_row)
        nrow.setContentsMargins(0, 2, 0, 2)
        nrow.setSpacing(6)
        self.name_edit = NameEdit()
        self.name_edit.setMaxLength(naming.MAX_STEM)
        self.name_edit.setPlaceholderText(t("Dosya adı", "File name"))
        self.name_edit.returnPressed.connect(self._apply_rename)
        self.name_edit.cancelled.connect(self._cancel_rename)
        self.suffix_label = QLabel(path.suffix)
        self.suffix_label.setObjectName("dim")
        self.name_ok = QPushButton(t("Kaydet", "Save"))
        self.name_ok.setObjectName("primary")
        self.name_ok.setCursor(Qt.PointingHandCursor)
        self.name_ok.clicked.connect(self._apply_rename)
        nrow.addWidget(self.name_edit, 1)
        nrow.addWidget(self.suffix_label)
        nrow.addWidget(self.name_ok)
        self.name_row.hide()
        col.addWidget(self.name_row)

        meta = []
        if duration:
            meta.append(format_elapsed(duration))
        try:
            meta.append(human_size(path.stat().st_size))
        except OSError:
            pass
        info = QLabel(" · ".join(meta))
        info.setObjectName("dim")
        col.addWidget(info)
        col.addSpacing(6)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        folder = QPushButton(t(" Klasörü aç", " Show in folder"))
        folder.setObjectName("primary")
        folder.setIcon(theme.glyph("folder", "white"))
        folder.setIconSize(QSize(15, 15))
        folder.clicked.connect(lambda: (reveal_in_explorer(self.path), self.close()))
        self.copy_btn = QPushButton(t(" Kopyala", " Copy"))
        self.copy_btn.setIcon(theme.glyph("copy"))
        self.copy_btn.setIconSize(QSize(15, 15))
        self.copy_btn.setToolTip(t("Videoyu panoya kopyala; istediğin yere yapıştır",
                                      "Copy the video to the clipboard; paste it anywhere"))
        self.copy_btn.clicked.connect(self._copy)
        self.share_btn = QPushButton(t(" Gönder", " Send"))
        self.share_btn.setIcon(theme.glyph("send"))
        self.share_btn.setIconSize(QSize(15, 15))
        self.share_btn.setToolTip(t("Videoyu ayarlardaki paylaşım hedefine gönder",
                                       "Send the video to the share target set in Settings"))
        self.share_btn.clicked.connect(self._on_share_clicked)
        self.share_btn.setVisible(can_share)
        for b in (folder, self.copy_btn, self.share_btn):
            b.setCursor(Qt.PointingHandCursor)
            buttons.addWidget(b)
        buttons.addStretch()
        col.addLayout(buttons)

        # ikincil eylemler: küçük bağlantı düğmeleri
        extra = QHBoxLayout()
        extra.setSpacing(4)
        self.gif_btn = QPushButton(t(" GIF yap", " Make GIF"))
        self.gif_btn.setIcon(theme.glyph("gif"))
        self.gif_btn.setToolTip(t("Videodan GIF üret (videonun yanına kaydedilir)",
                                     "Make a GIF from the video (saved next to it)"))
        self.gif_btn.clicked.connect(self._on_gif_clicked)
        self.blur_btn = QPushButton(t(" Bulanıklaştır", " Blur"))
        self.blur_btn.setIcon(theme.glyph("blur"))
        self.blur_btn.setToolTip(t("Videoda gizlenecek alanları seç", "Choose areas of the video to hide"))
        self.blur_btn.clicked.connect(lambda: (self.blur_requested.emit(), self.close()))
        self.blur_btn.setVisible(can_blur)
        self.trim_btn = QPushButton(t(" Kırp", " Trim"))
        self.trim_btn.setIcon(theme.glyph("trim"))
        self.trim_btn.setToolTip(t("Videonun başını ve sonunu kes", "Cut the start and end of the video"))
        self.trim_btn.clicked.connect(lambda: (self.trim_requested.emit(), self.close()))
        self.trim_btn.setVisible(can_blur)
        self.rename_btn = QPushButton(t(" Yeniden adlandır", " Rename"))
        self.rename_btn.setIcon(theme.glyph("rename"))
        self.rename_btn.setToolTip(t("Dosyanın adını değiştir (F2)", "Rename the file (F2)"))
        self.rename_btn.clicked.connect(self.start_rename)
        self.guide_btn = QPushButton(t(" Rehber", " Guide"))
        self.guide_btn.setIcon(theme.glyph("guide"))
        self.guide_btn.setToolTip(t("Tıklamalardan adım adım, ekran görüntülü rehber çıkar",
                                       "Make a step-by-step guide with screenshots from the clicks"))
        self.guide_btn.clicked.connect(self._on_guide_clicked)
        self.guide_btn.setVisible(steps.sidecar(path).exists())
        for b in (self.rename_btn, self.trim_btn, self.gif_btn, self.blur_btn, self.guide_btn):
            b.setObjectName("flat")
            b.setIconSize(QSize(14, 14))
            b.setCursor(Qt.PointingHandCursor)
            extra.addWidget(b)
        extra.addStretch()
        col.addSpacing(2)
        col.addLayout(extra)

        self.name_status = StatusLine()
        self.share_status = StatusLine()
        self.share_status.linkActivated.connect(self._copy_link)
        self.gif_status = StatusLine()
        self.gif_status.linkActivated.connect(self._on_gif_link)
        col.addWidget(self.name_status)
        col.addWidget(self.share_status)
        col.addWidget(self.gif_status)
        self.guide_status = StatusLine()
        self.guide_status.linkActivated.connect(self._on_guide_link)
        col.addWidget(self.guide_status)
        root.addLayout(col)
        self.card.setMinimumWidth(380 if can_share else 330)

        self._close_timer = QTimer(self)
        self._close_timer.setSingleShot(True)
        self._close_timer.timeout.connect(self.close)

    @property
    def sharing(self) -> bool:
        return self.share_status.state == "busy"

    @property
    def busy(self) -> bool:
        """Süren iş ya da okunmamış hata varken kendiliğinden kapanmaz."""
        return self.renaming or any(
            s.state in ("busy", "error") for s in (self.share_status, self.gif_status))

    # --- yeniden adlandırma ----------------------------------------------

    @property
    def renaming(self) -> bool:
        return not self.name_row.isHidden()

    def _set_name_label(self) -> None:
        self.name_label.setText(
            f'<a href="#" style="color:{theme.TEXT}; text-decoration:none">{_escape(self.path.name)}</a>')

    def _file_in_use(self) -> bool:
        return any(s.state == "busy" for s in (self.share_status, self.gif_status, self.guide_status))

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_F2 and not self.renaming:
            self.start_rename()
            return
        super().keyPressEvent(e)

    def start_rename(self) -> None:
        if self._file_in_use():
            self.name_status.set(t("Gönderme / GIF bitince yeniden adlandırabilirsin.",
                                   "You can rename once sending / GIF is done."), "error")
            self._show(self.name_status)
            return
        self.name_label.hide()
        self.name_row.show()
        self.rename_btn.setEnabled(False)
        self.name_edit.setText(self.path.stem)
        self.name_edit.selectAll()
        self._close_timer.stop()  # yazarken kapanmasın
        self._relayout()
        self.raise_()
        self.activateWindow()
        self.name_edit.setFocus(Qt.OtherFocusReason)

    def _cancel_rename(self) -> None:
        self.name_row.hide()
        self.name_label.show()
        self.rename_btn.setEnabled(True)
        if self.name_status.state == "error":
            self.name_status.hide()
        self._relayout()
        self._restart_timer()

    def _apply_rename(self) -> None:
        text = self.name_edit.text()
        if self._file_in_use():
            self.name_status.set(t("Dosya şu an kullanılıyor; iş bitince dene.",
                                   "The file is in use; try again when it's done."), "error")
            self._show(self.name_status)
            return
        try:
            new = naming.rename_file(self.path, text)
        except naming.RenameError as e:
            self.name_status.set(_escape(str(e)), "error")
            self._show(self.name_status)
            self.name_edit.setFocus()
            return
        changed = new.name != self.path.name
        steps.follow_rename(self.path, new)
        self.path = new
        self._set_name_label()
        self.name_row.hide()
        self.name_label.show()
        self.rename_btn.setEnabled(True)
        if changed:
            self.name_status.set(t(f"Adı değişti: {_escape(new.name)}", f"Renamed: {_escape(new.name)}"), "ok")
            self.renamed.emit(new)
            self._show(self.name_status)
        else:
            self.name_status.hide()
            self._relayout()
            self._restart_timer()

    def _relayout(self) -> None:
        if self.isVisible():
            self.place_bottom_right(QGuiApplication.primaryScreen().availableGeometry())
        else:
            self.adjustSize()

    def _copy(self):
        QGuiApplication.clipboard().setMimeData(file_mime(self.path))
        self.copy_btn.setText(t(" Kopyalandı", " Copied"))
        self.copy_btn.setIcon(theme.glyph("check", theme.SUCCESS))
        self._restart_timer(1500)

    def _restart_timer(self, ms: int = AUTO_CLOSE_MS) -> None:
        if self.busy:
            self._close_timer.stop()
        else:
            self._close_timer.start(ms)

    def _show(self, line: StatusLine) -> None:
        line.show()
        if self.isVisible():
            # kart büyüdü: sağ alt köşeye yapışık kalsın
            self.place_bottom_right(QGuiApplication.primaryScreen().availableGeometry())
        else:
            self.adjustSize()
        self._restart_timer()

    # --- paylaşım --------------------------------------------------------

    def _on_share_clicked(self):
        if self.link:
            self._copy_link()
            return
        self.share_requested.emit()

    def set_sharing(self, pct: int) -> None:
        self.share_btn.setEnabled(False)
        self.share_status.set(t(f"Gönderiliyor… %{pct}", f"Sending… {pct}%"), "busy")
        self._show(self.share_status)

    def set_shared(self, link: str | None) -> None:
        self.link = link
        if link:
            self.share_status.set(t(f"Gönderildi · {_link('bağlantıyı kopyala')}", f"Sent · {_link('copy link')}"), "ok")
            self.share_btn.setText(t(" Bağlantı", " Link"))
            self.share_btn.setToolTip(t("Sunucunun döndürdüğü bağlantıyı panoya kopyala",
                                       "Copy the link returned by the server to the clipboard"))
            self.share_btn.setIcon(theme.glyph("copy"))
            self.share_btn.setEnabled(True)
        else:
            self.share_status.set(t("Gönderildi.", "Sent."), "ok")
            self.share_btn.setText(t(" Gönderildi", " Sent"))
            self.share_btn.setIcon(theme.glyph("check", theme.SUCCESS))
        self._show(self.share_status)

    def set_share_failed(self, message: str) -> None:
        self.share_btn.setText(t(" Tekrar dene", " Try again"))
        self.share_btn.setIcon(theme.glyph("send"))
        self.share_btn.setEnabled(True)
        self.share_status.set(t("Gönderilemedi: ", "Couldn't send: ") + message, "error")
        self._show(self.share_status)  # hata okunsun diye kendiliğinden kapanmaz

    def _copy_link(self, *_):
        if self.link:
            QGuiApplication.clipboard().setText(self.link)
            self.share_btn.setText(t(" Kopyalandı", " Copied"))
            self.share_btn.setIcon(theme.glyph("check", theme.SUCCESS))
            self._restart_timer(1500)

    # --- GIF -------------------------------------------------------------

    def _on_gif_clicked(self):
        if self.gif_path:
            self._copy_gif()
            return
        frames = convert.gif_frames(self.duration, self.gif_fps)
        if frames > convert.GIF_WARN_FRAMES and not self._gif_confirmed:
            # uzun video: GIF çok büyük ve yavaş olur; önce sor
            trim = ""
            if not self.trim_btn.isHidden():
                trim = f' · <a href="trim" style="color:{theme.ACCENT_HOVER}">{t("önce kırp", "trim first")}</a>'
            self.gif_status.set(
                t(f"Video {format_elapsed(self.duration or 0)}: GIF {frames} kare olur, çok büyük olabilir. ",
                  f"Video is {format_elapsed(self.duration or 0)}: the GIF would have {frames} frames "
                  "and may be very large. ")
                + f'<a href="force" style="color:{theme.ACCENT_HOVER}">{t("yine de yap", "make it anyway")}</a>'
                f'{trim}', "error")
            self._show(self.gif_status)
            return
        self.gif_requested.emit()

    def set_gif_progress(self, pct: int) -> None:
        self.gif_btn.setEnabled(False)
        self.gif_status.set(t(f"GIF hazırlanıyor… %{pct}", f"Making GIF… {pct}%"), "busy")
        self._show(self.gif_status)

    def set_gif_done(self, gif: Path) -> None:
        self.gif_path = gif
        try:
            size = human_size(gif.stat().st_size)
        except OSError:
            size = "?"
        self.gif_status.set(
            t(f"GIF hazır ({size}) · {_link('kopyala')} · ", f"GIF ready ({size}) · {_link('copy')} · ")
            + f'<a href="show" style="color:{theme.ACCENT_HOVER}">{t("klasörde göster", "show in folder")}</a>',
            "ok"
        )
        self.gif_btn.setText(t(" GIF'i kopyala", " Copy GIF"))
        self.gif_btn.setEnabled(True)
        self._show(self.gif_status)

    def set_gif_failed(self, message: str) -> None:
        self.gif_btn.setText(t(" GIF yap", " Make GIF"))
        self.gif_btn.setEnabled(True)
        self.gif_status.set(t("GIF yapılamadı: ", "Couldn't make GIF: ") + message, "error")
        self._show(self.gif_status)

    def _on_guide_clicked(self) -> None:
        if self.guide_path and self.guide_path.exists():
            open_file(self.guide_path)
            return
        self.guide_requested.emit()

    def set_guide_progress(self, pct: int) -> None:
        self.guide_btn.setEnabled(False)
        self.guide_status.set(t(f"Rehber hazırlanıyor… %{pct}", f"Making guide… {pct}%"), "busy")
        self._show(self.guide_status)

    def set_guide_done(self, index: Path) -> None:
        self.guide_path = index
        self.guide_btn.setText(t(" Rehberi aç", " Open guide"))
        self.guide_btn.setEnabled(True)
        self.guide_status.set(
            t(f"Rehber hazır · {_link('aç')} · ", f"Guide ready · {_link('open')} · ")
            + f'<a href="show" style="color:{theme.ACCENT_HOVER}">{t("klasörde göster", "show in folder")}</a>',
            "ok")
        self._show(self.guide_status)
        open_file(index)

    def set_guide_cancelled(self) -> None:
        self.guide_btn.setEnabled(True)
        self.guide_status.set(t("Rehber oluşturulmadı.", "Guide not made."), "busy")
        self._show(self.guide_status)

    def set_guide_failed(self, message: str) -> None:
        self.guide_btn.setEnabled(True)
        self.guide_status.set(t("Rehber yapılamadı: ", "Couldn't make the guide: ") + _escape(message), "error")
        self._show(self.guide_status)

    def _on_guide_link(self, href: str) -> None:
        if not self.guide_path:
            return
        if href == "show":
            reveal_in_explorer(self.guide_path)
            self.close()
        else:
            open_file(self.guide_path)

    def _on_gif_link(self, href: str) -> None:
        if href == "force":
            self._gif_confirmed = True
            self.gif_status.hide()
            self._on_gif_clicked()
            return
        if href == "trim":
            self.trim_requested.emit()
            self.close()
            return
        if not self.gif_path:
            return
        if href == "show":
            reveal_in_explorer(self.gif_path)
            self.close()
        else:
            self._copy_gif()

    def _copy_gif(self) -> None:
        if self.gif_path:
            QGuiApplication.clipboard().setMimeData(file_mime(self.gif_path))
            self.gif_btn.setText(t(" Kopyalandı", " Copied"))
            self.gif_btn.setIcon(theme.glyph("check", theme.SUCCESS))
            self._restart_timer(1500)

    def popup(self):
        screen = QGuiApplication.primaryScreen().availableGeometry()
        self.place_bottom_right(screen)
        self.setWindowOpacity(0.0)
        self.show()
        anim = QPropertyAnimation(self, b"windowOpacity", self)
        anim.setDuration(180)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.start()
        self._close_timer.start(AUTO_CLOSE_MS)

    # fare üstündeyken kapanmasın
    def enterEvent(self, e):
        self._close_timer.stop()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._restart_timer(AUTO_CLOSE_MS // 2)
        super().leaveEvent(e)
