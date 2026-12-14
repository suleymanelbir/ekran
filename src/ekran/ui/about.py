"""Hakkında penceresi: sürüm, lisans, GitHub bağlantısı ve "Diğer projelerimiz".

Liste data/projects.json'dan okunur; pencere hiçbir yere bağlanmaz. Bağlantılar yalnız
kullanıcı tıklayınca varsayılan tarayıcıda açılır.
"""

from __future__ import annotations

from collections.abc import Callable
from urllib.parse import urlsplit

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ekran import __version__
from ekran.i18n import t
from ekran.project import APP_NAME, LICENSE_NAME, ProjectInfo, licenses_dir, load_projects
from ekran.ui import theme
from ekran.ui.notify import open_file


def display_url(url: str) -> str:
    """Bağlantının kısa gösterimi: alan adı (Play Store için "Google Play")."""
    parts = urlsplit(url)
    host = parts.netloc.removeprefix("www.")
    if host == "play.google.com":
        return "Google Play"
    if host == "github.com" and parts.path.strip("/"):
        return f"github.com/{parts.path.strip('/')}"
    return host or url


def link_label(url: str, text: str | None = None) -> QLabel:
    label = QLabel(
        f'<a href="{url}" style="color:{theme.ACCENT_HOVER}; text-decoration:none">'
        f"{text or display_url(url)}</a>"
    )
    label.setObjectName("link")
    label.setTextFormat(Qt.RichText)
    label.setTextInteractionFlags(Qt.LinksAccessibleByMouse | Qt.LinksAccessibleByKeyboard)
    label.setOpenExternalLinks(True)  # yalnız tıklanınca tarayıcı açılır
    label.setCursor(Qt.PointingHandCursor)
    label.setToolTip(url)
    return label


def _section(text: str) -> QLabel:
    label = QLabel(text.upper())
    label.setObjectName("section")
    return label


class AboutDialog(QDialog):
    """`on_check_update` verilirse "Güncellemeleri denetle" düğmesi görünür (tıklanınca çağrılır)."""

    def __init__(self, info: ProjectInfo | None = None, parent: QWidget | None = None,
                 on_check_update: Callable[[], None] | None = None):
        super().__init__(parent)
        info = info or load_projects()
        self.setObjectName("about")
        self.setWindowTitle(t(f"{APP_NAME} - Hakkında", f"{APP_NAME} - About"))
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setWindowIcon(theme.tray_icon(False))
        self.setStyleSheet(theme.STYLE)
        self.setMinimumWidth(620)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(6)

        # --- ekran: ad, sürüm, lisans, GitHub ---------------------------------
        head = QHBoxLayout()
        head.setSpacing(14)
        icon = QLabel()
        icon.setPixmap(theme.tray_icon(False).pixmap(48, 48))
        head.addWidget(icon, 0, Qt.AlignTop)
        names = QVBoxLayout()
        names.setSpacing(2)
        title = QLabel(APP_NAME)
        title.setFont(theme.font(16, bold=True))
        names.addWidget(title)
        self.version = QLabel(t(f"Sürüm {__version__} · Açık kaynak ekran kaydedici",
                                f"Version {__version__} · Open-source screen recorder"))
        self.version.setObjectName("dim")
        names.addWidget(self.version)
        self.update_note = QLabel()
        self.update_note.setObjectName("link")
        self.update_note.setTextFormat(Qt.RichText)
        self.update_note.setOpenExternalLinks(True)  # yalnız tıklanınca tarayıcı açılır
        self.update_note.hide()
        names.addWidget(self.update_note)
        head.addLayout(names, 1)
        root.addLayout(head)
        root.addSpacing(10)

        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(6)
        grid.addWidget(self._key(t("Lisans", "License")), 0, 0)
        lic = QLabel(
            t(f"{LICENSE_NAME} Lisansı", f"{LICENSE_NAME} License") + " &nbsp;·&nbsp; "
            f'<a href="#" style="color:{theme.ACCENT_HOVER}; text-decoration:none">'
            + t("lisans metinleri", "license texts") + "</a>"
        )
        lic.setObjectName("link")
        lic.setTextFormat(Qt.RichText)
        lic.linkActivated.connect(lambda _: open_file(licenses_dir()))  # yerel klasör
        grid.addWidget(lic, 0, 1)
        if info.github:
            grid.addWidget(self._key(t("Kaynak kod", "Source code")), 1, 0)
            grid.addWidget(link_label(info.github), 1, 1)
        grid.setColumnStretch(1, 1)
        root.addLayout(grid)
        ffmpeg = QLabel(
            t("Video kodlama için FFmpeg kullanılır; FFmpeg ayrı bir projedir ve GPL v3 "
              "lisansıyla dağıtılır.",
              "Video encoding uses FFmpeg, a separate project distributed under the GPL v3 "
              "license.")
        )
        ffmpeg.setObjectName("dim")
        ffmpeg.setWordWrap(True)
        root.addWidget(ffmpeg)

        # --- diğer projelerimiz ---------------------------------------------
        if info.groups or info.developer.name:
            line = QFrame()
            line.setFrameShape(QFrame.HLine)
            line.setStyleSheet(f"color: {theme.BORDER}; background: {theme.BORDER};")
            line.setFixedHeight(1)
            root.addSpacing(10)
            root.addWidget(line)
            root.addSpacing(8)
            heading = QLabel(t("Diğer projelerimiz", "Our other projects"))
            heading.setFont(theme.font(12, bold=True))
            root.addWidget(heading)
            self._developer(root, info)
            for group in info.groups:
                root.addSpacing(8)
                root.addWidget(_section(group.title))
                rows = QGridLayout()
                rows.setHorizontalSpacing(14)
                rows.setVerticalSpacing(5)
                for i, p in enumerate(group.projects):
                    name = QLabel(p.name)
                    name.setFont(theme.font(9.5, bold=True))
                    rows.addWidget(name, i, 0)
                    desc = QLabel(p.description)
                    desc.setObjectName("dim")
                    desc.setToolTip(p.description)
                    rows.addWidget(desc, i, 1)
                    if p.url:
                        rows.addWidget(link_label(p.url), i, 2, Qt.AlignRight)
                rows.setColumnMinimumWidth(0, 130)
                rows.setColumnStretch(1, 1)
                root.addLayout(rows)

        root.addSpacing(12)
        buttons = QHBoxLayout()
        self.check_btn: QPushButton | None = None
        if on_check_update:
            self.check_btn = QPushButton(t("Güncellemeleri denetle", "Check for updates"))
            self.check_btn.clicked.connect(on_check_update)
            buttons.addWidget(self.check_btn)
        buttons.addStretch(1)
        close = QPushButton(t("Kapat", "Close"))
        close.setObjectName("primary")
        close.setDefault(True)
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        root.addLayout(buttons)

    def set_update_status(self, text: str, url: str | None = None, busy: bool = False) -> None:
        """Denetim sonucu: `url` verilirse metin bağlantı olur (yeni sürüm sayfası)."""
        if url:
            self.update_note.setText(
                f'<a href="{url}" style="color:{theme.ACCENT_HOVER}; text-decoration:none">{text}</a>')
            self.update_note.setToolTip(url)
        else:
            self.update_note.setText(text)
            self.update_note.setToolTip("")
        self.update_note.setVisible(bool(text))
        if self.check_btn:
            self.check_btn.setEnabled(not busy)

    @staticmethod
    def _key(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("dim")
        return label

    @staticmethod
    def _developer(root: QVBoxLayout, info: ProjectInfo) -> None:
        dev = info.developer
        if not dev.name:
            return
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(QLabel(dev.name))
        for url in (dev.web, dev.github):
            if url:
                row.addWidget(link_label(url))
        row.addStretch(1)
        root.addLayout(row)
        if dev.slogan:
            slogan = QLabel(f"“{dev.slogan}”")
            slogan.setObjectName("dim")
            root.addWidget(slogan)

    def showEvent(self, e):
        super().showEvent(e)
        theme.dark_title_bar(self)
