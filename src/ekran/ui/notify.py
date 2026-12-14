"""Kayıt bitti bildirimi: sağ altta beliren kart.

[✓] Kayıt kaydedildi                         ×
    ekran_2026-12-13_21-04-10.mp4
    0:10 · 1,2 MB
    [Klasörü aç]  [Kopyala]  [Gönder]
    Gönderiliyor… %42

Dosya adına tıklamak videoyu açar. Fare üstündeyken ve gönderim sürerken kapanmaz.
"Gönder" yalnız paylaşım (webhook) ayarlanmışsa görünür.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QMimeData, QPropertyAnimation, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout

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


class DoneToast(theme.FloatingCard):
    share_requested = Signal()

    def __init__(self, path: Path, duration: float | None, can_share: bool = False):
        super().__init__()
        self.path = path
        self.sharing = False
        self.link: str | None = None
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
        title = QLabel("Kayıt kaydedildi")
        title.setObjectName("title")
        head.addWidget(title)
        head.addStretch()
        close = QPushButton("✕")
        close.setObjectName("close")
        close.setCursor(Qt.PointingHandCursor)
        close.clicked.connect(self.close)
        head.addWidget(close)
        col.addLayout(head)

        name = QLabel(f'<a href="#" style="color:{theme.TEXT}; text-decoration:none">{path.name}</a>')
        name.setToolTip("Videoyu aç")
        name.setCursor(Qt.PointingHandCursor)
        name.linkActivated.connect(lambda _: (open_file(self.path), self.close()))
        col.addWidget(name)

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
        folder = QPushButton(" Klasörü aç")
        folder.setObjectName("primary")
        folder.setIcon(theme.glyph("folder", "white"))
        folder.setIconSize(QSize(15, 15))
        folder.clicked.connect(lambda: (reveal_in_explorer(self.path), self.close()))
        self.copy_btn = QPushButton(" Kopyala")
        self.copy_btn.setIcon(theme.glyph("copy"))
        self.copy_btn.setIconSize(QSize(15, 15))
        self.copy_btn.setToolTip("Videoyu panoya kopyala; istediğin yere yapıştır")
        self.copy_btn.clicked.connect(self._copy)
        self.share_btn = QPushButton(" Gönder")
        self.share_btn.setIcon(theme.glyph("send"))
        self.share_btn.setIconSize(QSize(15, 15))
        self.share_btn.setToolTip("Videoyu ayarlardaki webhook adresine gönder")
        self.share_btn.clicked.connect(self._on_share_clicked)
        self.share_btn.setVisible(can_share)
        for b in (folder, self.copy_btn, self.share_btn):
            b.setCursor(Qt.PointingHandCursor)
            buttons.addWidget(b)
        buttons.addStretch()
        col.addLayout(buttons)

        self.share_status = QLabel("")
        self.share_status.setObjectName("dim")
        self.share_status.setWordWrap(True)
        self.share_status.setOpenExternalLinks(False)
        self.share_status.linkActivated.connect(self._copy_link)
        self.share_status.setMaximumWidth(360)
        self.share_status.hide()
        col.addWidget(self.share_status)
        root.addLayout(col)
        self.card.setMinimumWidth(380 if can_share else 330)

        self._close_timer = QTimer(self)
        self._close_timer.setSingleShot(True)
        self._close_timer.timeout.connect(self.close)

    def _copy(self):
        QGuiApplication.clipboard().setMimeData(file_mime(self.path))
        self.copy_btn.setText(" Kopyalandı")
        self.copy_btn.setIcon(theme.glyph("check", theme.SUCCESS))
        self._close_timer.start(1500)

    # --- paylaşım --------------------------------------------------------

    def _on_share_clicked(self):
        if self.link:
            self._copy_link()
            return
        self.share_requested.emit()

    def set_sharing(self, pct: int) -> None:
        self.sharing = True
        self._close_timer.stop()
        self.share_btn.setEnabled(False)
        self.share_status.setText(f"Gönderiliyor… %{pct}")
        self.share_status.setStyleSheet("")
        self._show_status()

    def set_shared(self, link: str | None) -> None:
        self.sharing = False
        self.link = link
        if link:
            self.share_status.setText(
                f'Gönderildi · <a href="#" style="color:{theme.ACCENT_HOVER}">bağlantıyı kopyala</a>'
            )
            self.share_btn.setText(" Bağlantı")
            self.share_btn.setToolTip("Sunucunun döndürdüğü bağlantıyı panoya kopyala")
            self.share_btn.setIcon(theme.glyph("copy"))
            self.share_btn.setEnabled(True)
        else:
            self.share_status.setText("Gönderildi.")
            self.share_btn.setText(" Gönderildi")
            self.share_btn.setIcon(theme.glyph("check", theme.SUCCESS))
        self.share_status.setStyleSheet(f"color: {theme.SUCCESS};")
        self._show_status()
        self._close_timer.start(AUTO_CLOSE_MS)

    def set_share_failed(self, message: str) -> None:
        self.sharing = False
        self.share_btn.setText(" Tekrar dene")
        self.share_btn.setIcon(theme.glyph("send"))
        self.share_btn.setEnabled(True)
        self.share_status.setText("Gönderilemedi: " + message)
        self.share_status.setStyleSheet("color: #ff8a8b;")
        self._show_status()
        self._close_timer.stop()  # hatayı okuyabilsin; kendisi kapatır

    def _show_status(self) -> None:
        grow = self.share_status.isHidden()
        self.share_status.show()
        if self.isVisible():
            # kart büyüdü: sağ alt köşeye yapışık kalsın
            self.place_bottom_right(QGuiApplication.primaryScreen().availableGeometry())
        elif grow:
            self.adjustSize()

    def _copy_link(self, *_):
        if self.link:
            QGuiApplication.clipboard().setText(self.link)
            self.share_btn.setText(" Kopyalandı")
            self.share_btn.setIcon(theme.glyph("check", theme.SUCCESS))
            self._close_timer.start(1500)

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
        if not self.sharing and not self.share_status.text().startswith("Gönderilemedi"):
            self._close_timer.start(AUTO_CLOSE_MS // 2)
        super().leaveEvent(e)
