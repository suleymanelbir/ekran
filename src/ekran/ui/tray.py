"""Sistem tepsisi uygulaması: simge, menü, kısayol, kayıt çubuğu ve bitti bildirimi."""

from __future__ import annotations

import logging
import time

from PySide6.QtCore import QObject, QRect, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QActionGroup, QCursor, QDesktopServices, QGuiApplication, QImage
from PySide6.QtWidgets import QApplication, QDialog, QMenu, QMessageBox, QSystemTrayIcon

from ekran import __version__, a11y, autostart, camera, convert, guide, screenshot, steps, update
from ekran.config import (
    DEFAULT_DRAW_HOTKEY,
    DEFAULT_HOTKEY,
    DEFAULT_PAUSE_HOTKEY,
    DEFAULT_REGION_HOTKEY,
    DEFAULT_SHOT_HOTKEY,
    DEFAULT_WINDOW_HOTKEY,
    Settings,
    config_dir,
)
from ekran.ffmpeg import FFmpegNotFound, find_ffmpeg
from ekran.i18n import t
from ekran.recorder import Recorder, RecordOptions, RecordResult, Region, default_output
from ekran.recorder.engine import fallback_options
from ekran.ui import theme
from ekran.ui.about import AboutDialog
from ekran.ui.camera import CameraOverlay
from ekran.ui.controller import (
    IDLE,
    PAUSED,
    PAUSING,
    RECORDING,
    RESUMING,
    STARTING,
    STOPPING,
    RecordingController,
)
from ekran.ui.countdown import CountdownOverlay
from ekran.ui.draw import DrawOverlay
from ekran.ui.hotkey import GlobalHotkey
from ekran.ui.inputs import InputOverlay
from ekran.ui.jobs import BackgroundJob
from ekran.ui.notify import DoneToast, open_file, reveal_in_explorer
from ekran.ui.overlay import RecordingBar, format_elapsed
from ekran.ui.region import RegionFrame, RegionSelector
from ekran.ui.settings import AUDIO_LABELS, SettingsDialog
from ekran.ui.share import ShareJob, share_ready
from ekran.ui.window import WindowSelector

log = logging.getLogger(__name__)

# Seçim katmanı kapandıktan sonra kayda başlamadan önce bekleme (karartma videoya girmesin)
REGION_START_DELAY_MS = 150
UPDATE_FIRST_DELAY_MS = 30_000          # açılıştan sonra ilk denetim (açılışı yavaşlatmasın)
UPDATE_POLL_MS = 3600_000               # saatte bir "denetim zamanı geldi mi" bakılır
MESSAGE_CLICK_WINDOW = 15               # sn: bildirime bu süre içinde tıklanırsa eylem çalışır


def _bring_to_front(widget) -> None:
    if widget.isMinimized():
        widget.showNormal()
    widget.show()
    widget.raise_()
    widget.activateWindow()


def _make_hotkey(text: str, default: str, hotkey_id: int) -> GlobalHotkey:
    try:
        return GlobalHotkey(text, hotkey_id)
    except ValueError:
        log.warning("Geçersiz kısayol %r; varsayılan %s kullanılıyor", text, default)
        return GlobalHotkey(default, hotkey_id)


class TrayApp(QObject):
    _mic_probed = Signal(bool)  # ön yoklama iş parçacığından

    def __init__(self, settings: Settings | None = None):
        super().__init__()
        self.settings = settings or Settings.load()
        self._has_mic: bool | None = None  # None: henüz bilinmiyor
        self._mic_probed.connect(self._on_mic_probe)
        self.ctrl = RecordingController(self._make_recorder)
        self.countdown = CountdownOverlay()
        self.countdown.finished.connect(self._on_countdown_done)
        self.countdown.cancelled.connect(self._on_countdown_cancelled)
        self._pending_make = None
        self._shown_warnings: set[str] = set()
        self._toast: DoneToast | None = None
        self._settings_dlg: SettingsDialog | None = None
        self._about_dlg: AboutDialog | None = None
        self._blur_dlg = None  # BlurDialog (ilk kullanımda yüklenir)
        self._trim_dlg = None  # TrimDialog
        self._jobs: list = []  # süren arka plan işleri (çöp toplayıcı silmesin)
        self._guide_editors: list = []  # açık rehber düzenleme pencereleri
        self.selector = RegionSelector()
        self.selector.selected.connect(self._on_region_selected)
        self.win_selector = WindowSelector()
        self.win_selector.selected.connect(self._on_region_selected)
        self.frame = RegionFrame()
        self.inputs = InputOverlay()  # tuş ve tıklama gösterimi (kayıt sırasında)
        self._steps: steps.StepLog | None = None  # rehber için adımlar (kayıt sırasında)
        self.cam = CameraOverlay()  # köşede kamera görüntüsü (kayıt sırasında)
        self.draw = DrawOverlay()  # kayıtta ekrana çizim
        self._capture_area: QRect | None = None  # kaydedilen alan (mantıksal); çizim tuvali burada
        self.cam.failed.connect(self._on_camera_failed)
        self._cameras: tuple[str, ...] | None = None  # None: henüz yoklanmadı
        self._region_rect: QRect | None = None  # kaydedilen alan (çerçeve için)
        self._shot = False  # alan seçici ekran görüntüsü için açık
        self._last_shot: tuple[float, object] | None = None  # (zaman, yol): son ekran görüntüsü
        self._msg_action = None  # (zaman, işlev): son bildirime tıklanınca çalışır
        self.latest: update.Release | None = None  # bilinen daha yeni sürüm
        self._update_job: BackgroundJob | None = None
        self._update_timer = QTimer(self)
        self._update_timer.setInterval(UPDATE_POLL_MS)
        self._update_timer.timeout.connect(self._maybe_check_update)
        self.selector.cancelled.connect(self._on_selector_cancelled)

        # simge ve menü
        self.tray = QSystemTrayIcon(theme.tray_icon(False))
        self.menu = QMenu()
        theme.style_menu(self.menu)
        self.act_toggle = QAction(self.menu)
        self.act_toggle.triggered.connect(self.toggle_recording)
        self.menu.addAction(self.act_toggle)
        self.act_pause = QAction(self.menu)
        self.act_pause.triggered.connect(self.ctrl.toggle_pause)
        self.act_pause.setVisible(False)
        self.menu.addAction(self.act_pause)
        self.act_region = QAction(self.menu)
        self.act_region.setIcon(theme.glyph("region"))
        self.act_region.triggered.connect(self.select_region)
        self.menu.addAction(self.act_region)
        self.act_window = QAction(self.menu)
        self.act_window.setIcon(theme.glyph("window"))
        self.act_window.triggered.connect(self.select_window)
        self.menu.addAction(self.act_window)
        self.act_shot = QAction(self.menu)
        self.act_shot.setIcon(theme.glyph("shot"))
        self.act_shot.triggered.connect(self.take_shot)
        self.menu.addAction(self.act_shot)
        self.menu.addSeparator()

        # Ses alt menüsü (seçim ayarlar.json'a yazılır, sonraki kayıtta geçerli)
        self.audio_menu = QMenu(t("Ses", "Audio"), self.menu)
        theme.style_menu(self.audio_menu)
        self.audio_group = QActionGroup(self.audio_menu)
        self.audio_group.setExclusive(True)
        self.audio_actions: dict[str, QAction] = {}
        for mode, label in AUDIO_LABELS.items():
            act = QAction(label, self.audio_menu)
            act.setCheckable(True)
            act.setData(mode)
            act.setChecked(mode == self.settings.audio)
            self.audio_group.addAction(act)
            self.audio_menu.addAction(act)
            self.audio_actions[mode] = act
        self.audio_group.triggered.connect(self._on_audio_chosen)
        self.menu.addMenu(self.audio_menu)
        self._update_audio_menu()

        act_folder = QAction(t("Kayıt klasörünü aç", "Open recordings folder"), self.menu)
        act_folder.setIcon(theme.glyph("folder"))
        act_folder.triggered.connect(self.open_folder)
        self.menu.addAction(act_folder)
        act_settings = QAction(t("Ayarlar…", "Settings…"), self.menu)
        act_settings.setIcon(theme.glyph("settings"))
        act_settings.triggered.connect(self.open_settings)
        self.menu.addAction(act_settings)
        self.act_update = QAction(self.menu)  # yeni sürüm varsa görünür
        self.act_update.setIcon(theme.glyph("info", theme.ACCENT_HOVER))
        self.act_update.triggered.connect(self.open_release_page)
        self.act_update.setVisible(False)
        self.menu.addAction(self.act_update)
        act_about = QAction(t("Hakkında", "About"), self.menu)
        act_about.setIcon(theme.glyph("info"))
        act_about.triggered.connect(self.open_about)
        self.menu.addAction(act_about)
        self.menu.addSeparator()
        act_quit = QAction(t("Çık", "Quit"), self.menu)
        act_quit.triggered.connect(self.quit)
        self.menu.addAction(act_quit)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.messageClicked.connect(self._on_message_clicked)

        # kısayollar
        self.hotkey = _make_hotkey(self.settings.hotkey, DEFAULT_HOTKEY, 1)
        self.hotkey.activated.connect(self.toggle_recording)
        self.region_hotkey = _make_hotkey(self.settings.region_hotkey, DEFAULT_REGION_HOTKEY, 2)
        self.region_hotkey.activated.connect(self._on_region_hotkey)
        self.settings.hotkey = self.hotkey.text
        self.window_hotkey = _make_hotkey(self.settings.window_hotkey, DEFAULT_WINDOW_HOTKEY, 3)
        self.window_hotkey.activated.connect(self._on_window_hotkey)
        self.shot_hotkey = _make_hotkey(self.settings.shot_hotkey, DEFAULT_SHOT_HOTKEY, 4)
        self.shot_hotkey.activated.connect(self._on_shot_hotkey)
        self.pause_hotkey = _make_hotkey(self.settings.pause_hotkey, DEFAULT_PAUSE_HOTKEY, 5)
        self.pause_hotkey.activated.connect(self._on_pause_hotkey)
        self.draw_hotkey = _make_hotkey(self.settings.draw_hotkey, DEFAULT_DRAW_HOTKEY, 6)
        self.draw_hotkey.activated.connect(self.toggle_draw)
        self.settings.draw_hotkey = self.draw_hotkey.text
        self.settings.region_hotkey = self.region_hotkey.text
        self.settings.window_hotkey = self.window_hotkey.text
        self.settings.shot_hotkey = self.shot_hotkey.text
        self.settings.pause_hotkey = self.pause_hotkey.text

        # kayıt çubuğu
        self.bar = RecordingBar(self.settings.hotkey)
        self.bar.stop_clicked.connect(self._on_bar_stop)
        self.bar.mic_toggled.connect(self.toggle_mic)
        self.bar.pause_clicked.connect(self.ctrl.toggle_pause)
        self.bar.draw_clicked.connect(self.toggle_draw)
        self.draw.mode_changed.connect(self._on_draw_mode)
        self._meter = QTimer(self)  # mikrofon seviye göstergesi
        self._meter.setInterval(80)
        self._meter.timeout.connect(self._update_meter)
        self._tick = QTimer(self)
        self._tick.setInterval(250)
        self._tick.timeout.connect(self._update_elapsed)

        self.ctrl.state_changed.connect(self._on_state)
        self.ctrl.started.connect(self._on_started)
        self.ctrl.resumed.connect(self._on_resumed)
        self.ctrl.finished.connect(self._on_finished)
        self.ctrl.failed.connect(self._on_failed)
        self._on_state(IDLE)

    def options(self, region: Region | None = None) -> RecordOptions:
        s = self.settings
        opts = RecordOptions(
            output=default_output(s), audio=s.audio, quality=s.crf, region=region,
            fps=s.fps_value, draw_mouse=s.show_cursor,
        )
        # Bu oturumda kayıt olağan ayarlarla başlayamadıysa doğrudan uyumlu ayarlarla başla
        return fallback_options(opts, self.ctrl.fallback)

    def _make_recorder(self) -> Recorder:
        return Recorder(self.options())

    # --- alan ------------------------------------------------------------

    def toggle_recording(self) -> None:
        """Başlat/durdur kısayolu, tepsi tıklaması ve menü: geri sayımı da yönetir."""
        if self.countdown.active:
            self.countdown.cancel()
        elif self.ctrl.state == IDLE:
            self._begin(None, None)
        else:
            self.ctrl.toggle()

    def _begin(self, make, area: QRect | None) -> None:
        """Kaydı başlat; ayarlarda geri sayım varsa önce say."""
        self._start_camera(area)  # geri sayım sırasında ısınsın
        secs = self.settings.countdown_seconds
        if secs <= 0:
            self.ctrl.start(make)
            return
        self._pending_make = make
        self.countdown.start(secs, area or QGuiApplication.primaryScreen().geometry())

    def _on_countdown_done(self) -> None:
        make, self._pending_make = self._pending_make, None
        # sayaç penceresi ekrandan silinsin, sonra başla (videoya girmesin)
        QTimer.singleShot(REGION_START_DELAY_MS, lambda: self.ctrl.start(make))

    def _on_countdown_cancelled(self) -> None:
        log.info("Geri sayım iptal edildi")
        self._pending_make = None
        self._region_rect = None
        self.cam.stop()

    def select_region(self) -> None:
        if (self.ctrl.state != IDLE or self.selector.active or self.win_selector.active
                or self.countdown.active):
            return
        self.selector.open()

    def _on_region_hotkey(self) -> None:
        if self.countdown.active:
            self.countdown.cancel()
        elif self.ctrl.state in (RECORDING, PAUSED):
            self.ctrl.stop()
        elif self.selector.active:
            self.selector.cancel()
        else:
            self.select_region()

    def select_window(self) -> None:
        if (self.ctrl.state != IDLE or self.win_selector.active or self.selector.active
                or self.countdown.active):
            return
        self.win_selector.open()

    def _on_window_hotkey(self) -> None:
        if self.countdown.active:
            self.countdown.cancel()
        elif self.ctrl.state in (RECORDING, PAUSED):
            self.ctrl.stop()
        elif self.win_selector.active:
            self.win_selector.cancel()
        else:
            self.select_window()

    @property
    def hotkeys(self) -> tuple[GlobalHotkey, ...]:
        return (self.hotkey, self.region_hotkey, self.window_hotkey, self.shot_hotkey, self.pause_hotkey,
                self.draw_hotkey)

    def _hint(self) -> str:
        s = self.settings
        return t(f"Tam ekran: {s.hotkey} · Alan: {s.region_hotkey} · Pencere: {s.window_hotkey}"
                 f" · Görüntü: {s.shot_hotkey}",
                 f"Full screen: {s.hotkey} · Region: {s.region_hotkey} · Window: {s.window_hotkey}"
                 f" · Screenshot: {s.shot_hotkey}")

    # --- ekran görüntüsü --------------------------------------------------

    def take_shot(self) -> None:
        if (self.ctrl.state != IDLE or self.selector.active or self.win_selector.active
                or self.countdown.active):
            return
        self._shot = True
        self.selector.open()

    def _on_shot_hotkey(self) -> None:
        if self.selector.active and self._shot:
            self.selector.cancel()
        else:
            self.take_shot()

    def _on_selector_cancelled(self) -> None:
        self._shot = False

    def _capture_shot(self, region: Region) -> BackgroundJob:
        out = screenshot.default_shot_path(self.settings)
        job = BackgroundJob(
            lambda _progress: screenshot.take_screenshot(region, out),
            expected=(convert.ConvertError, FFmpegNotFound, OSError),
        )
        job.done.connect(self._on_shot_done)
        job.failed.connect(lambda msg: self.tray.showMessage(
            t("Ekran görüntüsü alınamadı", "Couldn't take screenshot"), msg[-300:], QSystemTrayIcon.Warning, 8000))
        job.start()
        return job

    def _on_shot_done(self, path) -> None:
        image = QImage(str(path))
        if not image.isNull():
            QApplication.clipboard().setImage(image)
        self._last_shot = (time.monotonic(), path)
        self._msg_action = (time.monotonic(), lambda: reveal_in_explorer(path))
        self.tray.showMessage(
            t("Ekran görüntüsü panoda", "Screenshot copied to clipboard"),
            t(f"{path.name} · istediğin yere yapıştırabilirsin. Tıkla: klasörde göster",
              f"{path.name} · paste it anywhere. Click to show in folder"),
            QSystemTrayIcon.Information, 5000,
        )

    def _on_message_clicked(self) -> None:
        action, self._msg_action = self._msg_action, None
        if action and time.monotonic() - action[0] < MESSAGE_CLICK_WINDOW:
            action[1]()

    def toggle_draw(self) -> None:
        """Çizim kipini aç / kapat (yalnız kayıt ya da duraklatma sırasında)."""
        if self.ctrl.state not in (RECORDING, PAUSED) or self._capture_area is None:
            return
        self.draw.toggle(self._capture_area)

    def _on_draw_mode(self, on: bool) -> None:
        self.bar.draw_btn.setChecked(on)
        if on:
            self.bar.raise_()  # tuval çubuğu örtmesin

    def _on_pause_hotkey(self) -> None:
        if self.ctrl.state in (RECORDING, PAUSED):
            self.ctrl.toggle_pause()

    def _on_region_selected(self, region: Region, logical: QRect) -> None:
        if self._shot:
            self._shot = False
            # karartma ekrandan silinsin, sonra çek
            QTimer.singleShot(REGION_START_DELAY_MS, lambda: self._capture_shot(region))
            return
        self._region_rect = logical
        opts = self.options(region)
        # karartma pencereleri ekrandan silinsin, sonra başla
        QTimer.singleShot(
            REGION_START_DELAY_MS, lambda: self._begin(lambda: Recorder(opts), logical)
        )

    # --- ayarlar ---------------------------------------------------------

    def open_settings(self) -> None:
        if self._settings_dlg:
            self._settings_dlg.raise_()
            self._settings_dlg.activateWindow()
            return
        # Pencere açıkken kısayolları bırak: yeni kısayol girilirken eskileri yutmasın
        for hk in self.hotkeys:
            hk.unregister()
        dlg = self._settings_dlg = SettingsDialog(self.settings, self._has_mic, cameras=self._cameras)
        dlg.finished.connect(self._on_settings_closed)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _on_settings_closed(self, _code: int) -> None:
        dlg, self._settings_dlg = self._settings_dlg, None
        new = dlg.result_settings if dlg else None
        if new:
            self.apply_settings(new, dlg.autostart_wanted)
        self._register_hotkeys(announce=False)
        if dlg:
            dlg.deleteLater()

    def apply_settings(self, new: Settings, autostart_on: bool | None = None) -> None:
        # Pencere açıkken yapılan denetimin kaydı, pencerenin eski kopyasıyla ezilmesin
        new.update_last, new.update_seen = self.settings.update_last, self.settings.update_seen
        self.settings = new
        if autostart_on is not None and autostart.available() and autostart_on != autostart.is_enabled():
            try:
                autostart.set_enabled(autostart_on)
            except OSError:
                log.warning("Başlangıç ayarı yazılamadı", exc_info=True)
        try:
            new.save()
        except OSError:
            log.warning("Ayarlar kaydedilemedi", exc_info=True)
        texts = (new.hotkey, new.region_hotkey, new.window_hotkey, new.shot_hotkey, new.pause_hotkey,
                 new.draw_hotkey)
        for hk, text in zip(self.hotkeys, texts, strict=True):
            if hk.text != text:
                hk.set_text(text)  # kayıtlı değil; _register_hotkeys kaydeder
        self.audio_actions[new.audio].setChecked(True)
        self._update_audio_menu()
        self._on_state(self.ctrl.state)
        log.info("Ayarlar kaydedildi: %s", new)

    def _register_hotkeys(self, announce: bool) -> bool:
        busy = [hk.text for hk in self.hotkeys if not hk.register()]
        if busy:
            self.tray.showMessage(
                "ekran",
                t(f"{', '.join(busy)} kısayolu başka bir uygulama tarafından kullanılıyor. "
                  "Ayarlardan değiştirebilir ya da tepsi menüsünü kullanabilirsin.",
                  f"The {', '.join(busy)} shortcut is used by another app. "
                  "Change it in Settings or use the tray menu."),
                QSystemTrayIcon.Warning,
            )
        elif announce:
            self.tray.showMessage(
                t("ekran hazır", "ekran is ready"),
                t(f"{self._hint()} · ya da tepsi simgesine tıkla.",
                  f"{self._hint()} · or click the tray icon."),
                theme.tray_icon(False),
                4000,
            )
        return not busy

    # --- hakkında / tek kopya --------------------------------------------

    def open_about(self) -> None:
        if self._about_dlg is None:
            dlg = self._about_dlg = AboutDialog(on_check_update=lambda: self.check_update(manual=True))
            dlg.finished.connect(self._on_about_closed)
            if self.latest:
                dlg.set_update_status(t(f"Yeni sürüm var: {self.latest.version} · indir",
                                         f"New version available: {self.latest.version} · download"),
                                       self.latest.url)
        _bring_to_front(self._about_dlg)

    # --- güncelleme ------------------------------------------------------

    def _maybe_check_update(self) -> None:
        if self.settings.update_check and update.due(self.settings.update_last):
            self.check_update(manual=False)

    def check_update(self, manual: bool = False) -> BackgroundJob | None:
        """GitHub'a son sürümü sor. `manual`: kullanıcı istedi (sonuç her durumda söylenir)."""
        if self._update_job and self._update_job.running:
            return self._update_job
        if self._about_dlg and manual:
            self._about_dlg.set_update_status(t("Denetleniyor…", "Checking…"), busy=True)
        job = self._update_job = BackgroundJob(
            lambda _progress: update.fetch_latest(), expected=(update.UpdateError,))
        job.done.connect(lambda rel: self._on_update_info(rel, manual))
        job.failed.connect(lambda msg: self._on_update_failed(msg, manual))
        job.start()
        return job

    def _on_update_info(self, rel: update.Release, manual: bool) -> None:
        self.settings.update_last = f"{time.time():.0f}"
        newer = update.is_newer(rel.version)
        announce = newer and (manual or rel.version != self.settings.update_seen)
        if announce:
            self.settings.update_seen = rel.version
        try:
            self.settings.save()
        except OSError:
            log.warning("Ayarlar kaydedilemedi", exc_info=True)
        self.latest = rel if newer else None
        self.act_update.setVisible(newer)
        if newer:
            self.act_update.setText(t(f"Yeni sürüm: {rel.version} · indir", f"New version: {rel.version} · download"))
        dlg = self._about_dlg
        if dlg:
            if newer:
                dlg.set_update_status(t(f"Yeni sürüm var: {rel.version} · indir",
                                         f"New version available: {rel.version} · download"), rel.url)
            else:
                dlg.set_update_status(t(f"Güncel: {__version__} son sürüm",
                                         f"Up to date: {__version__} is the latest version"))
        if announce:
            self._msg_action = (time.monotonic(), self.open_release_page)
            self.tray.showMessage(
                t(f"ekran {rel.version} çıktı", f"ekran {rel.version} is out"),
                t(f"Kurulu sürüm {__version__}. Tıkla: indirme sayfasını aç",
                  f"Installed version: {__version__}. Click to open the download page"),
                theme.tray_icon(False), 10000,
            )
        elif manual and not newer and not dlg:
            self.tray.showMessage(t("ekran güncel", "ekran is up to date"),
                                  t(f"Kurulu sürüm {__version__} son sürüm.",
                                    f"Installed version {__version__} is the latest."),
                                  theme.tray_icon(False), 4000)

    def _on_update_failed(self, message: str, manual: bool) -> None:
        if not manual:
            return  # kendiliğinden denetimde sessiz kal (internet yok vb.); sonra yeniden denenir
        if self._about_dlg:
            self._about_dlg.set_update_status(t("Denetlenemedi: internet bağlantısını kontrol et",
                                                "Couldn't check. Are you connected to the internet?"))
        else:
            self.tray.showMessage(t("Güncelleme denetlenemedi", "Couldn't check for updates"), message[:300], QSystemTrayIcon.Warning, 6000)

    def open_release_page(self) -> None:
        QDesktopServices.openUrl(QUrl(self.latest.url if self.latest else update.RELEASES_URL))

    def _on_about_closed(self, _code: int) -> None:
        dlg, self._about_dlg = self._about_dlg, None
        if dlg:
            dlg.deleteLater()

    def bring_forward(self) -> None:
        """Uygulama ikinci kez açıldı: açık pencereyi öne getir, yoksa hazır olduğunu söyle."""
        log.info("İkinci açılış isteği")
        dialogs = (self._settings_dlg, self._about_dlg, self._blur_dlg, self._trim_dlg)
        windows = [w for w in dialogs if w and w.isVisible()]
        if windows:
            for w in windows:
                _bring_to_front(w)
            return
        if self.ctrl.state in (RECORDING, STOPPING, PAUSING, PAUSED, RESUMING):
            self.tray.showMessage(
                t("ekran zaten açık", "ekran is already running"),
                t("Kayıt sürüyor; durdurmak için çubuktaki Durdur'a bas.",
                  "Recording in progress; press Stop on the bar to stop it."),
                theme.tray_icon(True), 4000,
            )
            return
        self.tray.showMessage(
            t("ekran zaten açık", "ekran is already running"),
            t(f"{self._hint()} · ya da tepsi simgesine tıkla.",
              f"{self._hint()} · or click the tray icon."),
            theme.tray_icon(False),
            4000,
        )

    # --- ses -------------------------------------------------------------

    def _on_audio_chosen(self, act: QAction) -> None:
        self.settings.audio = act.data()
        log.info("Ses seçimi: %s", self.settings.audio)
        try:
            self.settings.save()
        except OSError:
            log.warning("Ayarlar kaydedilemedi", exc_info=True)
        self._update_audio_menu()

    def _update_audio_menu(self) -> None:
        mode = self.settings.audio
        self.audio_menu.setTitle(t(f"Ses: {AUDIO_LABELS[mode]}", f"Audio: {AUDIO_LABELS[mode]}"))
        icon = {"none": "mute", "system": "speaker"}.get(mode, "mic")
        color = theme.RECORD if mode in ("mic", "both") else theme.TEXT
        self.audio_menu.setIcon(theme.glyph(icon, color))
        has_mic = self._has_mic
        for m in ("mic", "both"):
            act = self.audio_actions[m]
            act.setEnabled(has_mic is not False or act.isChecked())
            suffix = t("  (mikrofon bulunamadı)", "  (no microphone found)") if has_mic is False else ""
            act.setText(AUDIO_LABELS[m] + suffix)

    def _on_mic_probe(self, has_mic: bool) -> None:
        self._has_mic = has_mic
        self._update_audio_menu()

    # --- yaşam döngüsü ---------------------------------------------------

    def show(self) -> None:
        self.tray.show()
        self._register_hotkeys(announce=True)
        # Yoklamaları (monitörler, ddagrab, kodlayıcı) önceden yap: ilk kayıt hızlı başlasın
        QTimer.singleShot(0, self._prewarm)
        QTimer.singleShot(UPDATE_FIRST_DELAY_MS, self._maybe_check_update)
        self._update_timer.start()

    def _prewarm(self) -> None:
        import threading

        def work():
            try:
                rec = Recorder(RecordOptions(audio="both"))  # ses aygıtlarını da yokla
                self._mic_probed.emit(rec.plan.mic is not None)
                self._cameras = camera.video_devices(str(rec.ffmpeg))
            except Exception:
                log.warning("Ön yoklama başarısız", exc_info=True)

        threading.Thread(target=work, daemon=True).start()

    def quit(self) -> None:
        if self.ctrl.state in (RECORDING, PAUSED):
            self.bar.set_saving()
            QApplication.processEvents()
            result = self.ctrl.stop_blocking()
            if result:
                log.info("Kapanışta kayıt kaydedildi: %s", result.path)
        self.selector.cancel()
        self.win_selector.cancel()
        self.countdown.cancel()
        self.countdown.close()
        self.inputs.close()
        self.cam.stop()
        self.draw.stop()
        if self._about_dlg:
            self._about_dlg.close()
        for hk in self.hotkeys:
            hk.unregister()
        self.tray.hide()
        QApplication.quit()

    # --- eylemler --------------------------------------------------------

    def open_folder(self) -> None:
        folder = self.settings.output_dir
        folder.mkdir(parents=True, exist_ok=True)
        open_file(folder)

    def toggle_mic(self) -> None:
        rec = self.ctrl.recorder
        if self.ctrl.state != RECORDING or not rec or not rec.plan.mic:
            return
        if self.ctrl.set_mic_muted(not self.ctrl.mic_muted):
            self.bar.set_mic_muted(self.ctrl.mic_muted)

    def _update_meter(self) -> None:
        rec = self.ctrl.recorder if self.ctrl.state == RECORDING else None
        self.bar.set_mic_level(rec.mic_level if rec else None)

    def _on_bar_stop(self) -> None:
        log.info("Kayıt çubuğundan durdur")
        self.ctrl.stop()

    def _on_tray_activated(self, reason) -> None:
        if reason != QSystemTrayIcon.Trigger:  # yalnız sol tık
            return
        log.info("Tepsi simgesine tıklandı")
        if self.settings.click_records or self.countdown.active:
            self.toggle_recording()
            return
        # Varsayılan: menüyü aç (yanlışlıkla kayıt başlamasın/durmasın)
        self.menu.popup(QCursor.pos())
        self.menu.activateWindow()  # Windows: dışarı tıklanınca menü kapansın

    # --- durum -----------------------------------------------------------

    def _on_state(self, state: str) -> None:
        hk = self.settings.hotkey
        recording = state in (RECORDING, STOPPING, PAUSING, PAUSED, RESUMING)
        self.act_pause.setVisible(state in (RECORDING, PAUSING, PAUSED, RESUMING))
        self.act_pause.setEnabled(state in (RECORDING, PAUSED))
        paused = state in (PAUSED, RESUMING)
        self.act_pause.setText(t("Kaydı sürdür", "Resume recording") if paused
                                 else t("Kaydı duraklat", "Pause recording"))
        self.act_pause.setIcon(theme.glyph("play" if paused else "pause"))
        self.tray.setIcon(theme.tray_icon(recording))
        self.act_region.setText(t(f"Alan kaydet\t{self.settings.region_hotkey}",
                                    f"Record region\t{self.settings.region_hotkey}"))
        self.act_region.setEnabled(state == IDLE)
        self.act_window.setText(t(f"Pencere kaydet\t{self.settings.window_hotkey}",
                                    f"Record window\t{self.settings.window_hotkey}"))
        self.act_window.setEnabled(state == IDLE)
        self.act_shot.setText(t(f"Ekran görüntüsü al\t{self.settings.shot_hotkey}",
                                  f"Take screenshot\t{self.settings.shot_hotkey}"))
        self.act_shot.setEnabled(state == IDLE)
        self.act_pause.setText(f"{self.act_pause.text()}\t{self.settings.pause_hotkey}")
        if state == IDLE:
            self.act_toggle.setText(t(f"Tam ekranı kaydet\t{hk}", f"Record full screen\t{hk}"))
            self.act_toggle.setIcon(theme.glyph("record", theme.RECORD))
            self.act_toggle.setEnabled(True)
            self.tray.setToolTip(
                t(f"ekran - {'tıkla ya da ' if self.settings.click_records else ''}{hk}: tam ekran · "
                  f"{self.settings.region_hotkey}: alan · "
                  f"{self.settings.window_hotkey}: pencere · {self.settings.shot_hotkey}: görüntü",
                  f"ekran - {'click or ' if self.settings.click_records else ''}{hk}: full screen · "
                  f"{self.settings.region_hotkey}: region · "
                  f"{self.settings.window_hotkey}: window · {self.settings.shot_hotkey}: screenshot")
            )
            self._tick.stop()
            self._meter.stop()
            self.bar.hide()
            self.frame.hide()
            self.inputs.stop()
            self.cam.stop()
            self.draw.stop()
            self._capture_area = None
            self._region_rect = None
        elif state == STARTING:
            self.act_toggle.setText(t("Başlatılıyor…", "Starting…"))
            self.act_toggle.setEnabled(False)
            self.tray.setToolTip(t("ekran - kayıt başlatılıyor", "ekran - starting recording"))
            self.bar.set_starting()
            self.bar.place_top_center(QGuiApplication.primaryScreen().geometry())
            self.bar.show()
        elif state == RECORDING:
            self.act_toggle.setText(f"Kaydı durdur\t{hk}")
            self.act_toggle.setIcon(theme.glyph("stop", theme.RECORD))
            self.act_toggle.setEnabled(True)
            self._tick.start()
        elif state in (PAUSING, PAUSED, RESUMING):
            self._tick.stop()
            e = self.ctrl.elapsed
            if state == PAUSED:
                self.act_toggle.setText(f"Kaydı durdur\t{hk}")
                self.act_toggle.setEnabled(True)
                self.bar.set_paused(e)
                self.tray.setToolTip(t(f"ekran - duraklatıldı {format_elapsed(e)}", f"ekran - paused {format_elapsed(e)}"))
            else:
                self.act_toggle.setEnabled(False)
                self.bar.set_transition(
                    t("Duraklatılıyor…", "Pausing…") if state == PAUSING else t("Sürdürülüyor…", "Resuming…"),
                    state == PAUSING)
        elif state == STOPPING:
            self.inputs.stop()
            self.draw.set_drawing(False)  # çizimler son kareye kadar kalır; fare serbest
            self.act_toggle.setText(t("Kaydediliyor…", "Saving…"))
            self.act_toggle.setEnabled(False)
            self.tray.setToolTip(t("ekran - dosya yazılıyor", "ekran - saving file"))
            self._tick.stop()
            self.bar.set_saving()

    def _update_elapsed(self) -> None:
        e = self.ctrl.elapsed
        self.bar.set_recording(e)
        rec = self.ctrl.recorder
        mic = ""
        if rec and rec.plan.mic:
            mic = t(" · mikrofon sessizde", " · mic muted") if rec.mic_muted else t(" · mikrofon açık", " · mic on")
        self.tray.setToolTip(t(f"ekran - kaydediliyor {format_elapsed(e)}{mic}", f"ekran - recording {format_elapsed(e)}{mic}"))

    def _on_started(self, rec: Recorder) -> None:
        # Çubuğu kaydedilen monitöre taşı (Qt ekran adı = \\.\DISPLAYn)
        screen = QGuiApplication.primaryScreen()
        if rec.monitor:
            for s in QGuiApplication.screens():
                if s.name() == rec.monitor.device:
                    screen = s
                    break
        self.bar.set_recording(0)
        self.bar.set_audio(rec.plan.system_audio, rec.plan.mic is not None)
        if rec.plan.mic:
            self._meter.start()
        area = self._region_rect if rec.opts.region else None
        self._capture_area = QRect(area) if area is not None else screen.geometry()
        if area is not None:
            self.frame.show_around(area)
            self._place_bar_near(area, screen.geometry())
        else:
            self.bar.place_top_center(screen.geometry())
            if self.cam.bubble and screen != QGuiApplication.primaryScreen():
                self.cam.bubble.place(screen.geometry())  # kaydedilen monitöre taşı
        s = self.settings
        self._steps = self._make_step_log(rec) if s.record_steps else None
        wanted = s.show_keys != "off" or s.show_clicks or self._steps is not None
        if wanted and not self.inputs.start(area or screen.geometry(), s.show_keys, s.show_clicks,
                                            self._steps):
            log.warning("Tuş/tıklama gösterimi başlatılamadı")
        new = [w for w in rec.warnings if w not in self._shown_warnings]
        if new:
            # Aynı uyarıyı her kayıtta tekrar gösterme
            self._shown_warnings.update(new)
            self.tray.showMessage("ekran", "\n".join(new), QSystemTrayIcon.Information, 8000)

    def _camera_command(self) -> list[str] | None:
        """Ayardaki kameranın FFmpeg komutu; kapalıysa ya da kamera yoksa None."""
        s = self.settings
        if not s.camera:
            return None
        ffmpeg = str(find_ffmpeg())
        devices = self._cameras if self._cameras is not None else camera.video_devices(ffmpeg)
        device = camera.resolve_device(s.camera, devices)
        if device is None:
            self._on_camera_failed(t("Kamera bulunamadı; kayıt kamerasız sürüyor.",
                                     "No camera found; recording without it."))
            return None
        return camera.feed_command(ffmpeg, camera.dshow_input(device))

    def _start_camera(self, area: QRect | None) -> None:
        try:
            cmd = self._camera_command()
        except FFmpegNotFound:
            return
        if cmd:
            self.cam.start(cmd, area or QGuiApplication.primaryScreen().geometry(),
                           camera.SIZES[self.settings.camera_size])

    def _on_camera_failed(self, message: str) -> None:
        self.tray.showMessage(t("Kamera", "Camera"), message[-300:], QSystemTrayIcon.Warning, 6000)

    def _make_step_log(self, rec: Recorder) -> steps.StepLog:
        """Olayların videodaki zamanı: duraklatılan aralıklar hariç geçen süre."""
        o = rec.opts
        if o.region:
            area = (o.region.x, o.region.y, o.region.width, o.region.height)
        elif o.window:
            area = steps.window_rect(o.window)
        elif rec.monitor:
            m = rec.monitor
            area = (m.x, m.y, m.width, m.height)
        else:
            area = None
        ctrl = self.ctrl
        return steps.StepLog(lambda: ctrl.elapsed if ctrl.state == RECORDING else None,
                             area, steps.foreground_title, describe=a11y.element_at)

    def _on_resumed(self, rec: Recorder) -> None:
        self.bar.set_recording(self.ctrl.elapsed)
        self.bar.set_mic_muted(self.ctrl.mic_muted)

    def _place_bar_near(self, area: QRect, screen_geom: QRect, gap: int = 10) -> None:
        """Çubuğu alanın üstüne, sığmazsa altına, o da olmazsa ekranın üstüne koy."""
        self.bar.adjustSize()
        h, w = self.bar.height(), self.bar.width()
        x = area.center().x() - w // 2
        x = max(screen_geom.left() + gap, min(x, screen_geom.right() - w - gap))
        if area.top() - h - gap >= screen_geom.top():
            self.bar.move(x, area.top() - h - gap)
        elif area.bottom() + h + gap <= screen_geom.bottom():
            self.bar.move(x, area.bottom() + gap)
        else:
            self.bar.place_top_center(screen_geom)

    def _on_finished(self, result: RecordResult) -> None:
        log_, self._steps = self._steps, None
        if log_:
            try:
                log_.save(result.path)
            except OSError:
                log.warning("Adımlar yazılamadı", exc_info=True)
        duration = result.frames / result.plan.fps if result.frames else None
        if self._toast and not self._toast.sharing:
            self._toast.close()
        self.show_done(result.path, duration)

    def show_done(self, path, duration: float | None, title: str | None = None) -> DoneToast:
        """Bitti bildirimi: kayıttan sonra ve bulanıklaştırılmış video üretilince."""
        if title is None:
            title = t("Kayıt kaydedildi", "Recording saved")
        can_share = share_ready(self.settings)
        toast = self._toast = DoneToast(path, duration, can_share, can_blur=True, title=title,
                                        gif_fps=int(self.settings.gif_fps))
        toast.destroyed.connect(lambda *_: self._toast is toast and setattr(self, "_toast", None))
        # toast.path: kullanıcı karttan yeniden adlandırmış olabilir
        toast.share_requested.connect(lambda: self.share(toast.path, duration, toast))
        toast.gif_requested.connect(lambda: self.make_gif(toast.path, toast))
        toast.blur_requested.connect(lambda: self.open_blur(toast.path))
        toast.trim_requested.connect(lambda: self.open_trim(toast.path))
        toast.guide_requested.connect(lambda: self.make_guide(toast.path, toast))
        toast.popup()
        if self.settings.ask_name and not (can_share and self.settings.share_auto):
            toast.start_rename()
        if can_share and self.settings.share_auto:
            self.share(path, duration, toast)
        return toast

    def open_blur(self, path) -> None:
        from ekran.ui.blur import BlurDialog

        if self._blur_dlg:
            _bring_to_front(self._blur_dlg)
            return
        try:
            dlg = BlurDialog(path, crf=self.settings.crf)
        except (convert.ConvertError, FFmpegNotFound, OSError) as e:
            self.tray.showMessage(t("Bulanıklaştırma açılamadı", "Couldn't open Blur"), str(e)[:400], QSystemTrayIcon.Warning, 8000)
            return
        self._blur_dlg = dlg
        dlg.produced.connect(lambda out, dur: self.show_done(
            out, dur, t("Gizlenmiş video kaydedildi", "Blurred video saved")))
        dlg.finished.connect(self._on_blur_closed)
        _bring_to_front(dlg)

    def open_trim(self, path) -> None:
        from ekran.ui.trim import TrimDialog

        if self._trim_dlg:
            _bring_to_front(self._trim_dlg)
            return
        try:
            dlg = TrimDialog(path, crf=self.settings.crf)
        except (convert.ConvertError, FFmpegNotFound, OSError) as e:
            self.tray.showMessage(t("Kırpma açılamadı", "Couldn't open Trim"), str(e)[:400], QSystemTrayIcon.Warning, 8000)
            return
        self._trim_dlg = dlg
        dlg.produced.connect(lambda out, dur: self.show_done(
            out, dur, t("Kırpılmış video kaydedildi", "Trimmed video saved")))
        dlg.finished.connect(self._on_trim_closed)
        _bring_to_front(dlg)

    def _on_trim_closed(self, _code: int) -> None:
        dlg, self._trim_dlg = self._trim_dlg, None
        if dlg:
            dlg.deleteLater()

    def _on_blur_closed(self, _code: int) -> None:
        dlg, self._blur_dlg = self._blur_dlg, None
        if dlg:
            dlg.deleteLater()

    # --- kayıt sonrası işler (paylaşım, GIF) -----------------------------

    def _attach(self, job, toast: DoneToast | None, *, progress, done, failed,
                done_msg, fail_title: str) -> None:
        """İşi bildirime bağla; bildirim kapandıysa sonucu tepsi balonunda göster."""
        self._jobs.append(job)
        alive = {"toast": toast}

        def live() -> DoneToast | None:
            t = alive["toast"]
            try:
                return t if t is not None and t.isVisible() else None
            except RuntimeError:  # C++ nesnesi silinmiş
                return None

        def on_progress(pct: int) -> None:
            if t := live():
                progress(t, pct)

        def on_done(res) -> None:
            self._jobs.remove(job)
            if t := live():
                done(t, res)
            elif msg := done_msg(res):  # None: sonucu kendisi gösteriyor
                title, text = msg
                self.tray.showMessage(title, text, theme.tray_icon(False), 5000)

        def on_failed(msg: str) -> None:
            self._jobs.remove(job)
            if t := live():
                failed(t, msg)
            else:
                self.tray.showMessage(fail_title, msg[:400], QSystemTrayIcon.Warning, 10000)

        job.progress.connect(on_progress)
        job.done.connect(on_done)
        job.failed.connect(on_failed)
        if toast:
            toast.destroyed.connect(lambda *_: alive.update(toast=None))
            progress(toast, 0)
        job.start()

    def share(self, path, duration: float | None, toast: DoneToast | None = None) -> ShareJob | None:
        """Videoyu webhook'a gönder. İlerleme bildirimde; bildirim kapandıysa tepside."""
        if not share_ready(self.settings):
            return None
        job = ShareJob(self.settings, path, duration)
        self._attach(
            job, toast,
            progress=lambda t, pct: t.set_sharing(pct),
            done=lambda t, res: t.set_shared(res.link),
            failed=lambda t, msg: t.set_share_failed(msg),
            done_msg=lambda res: (t("Gönderildi", "Sent"), path.name + (f"\n{res.link}" if res.link else "")),
            fail_title=t("Gönderilemedi", "Couldn't send"),
        )
        return job

    def make_gif(self, path, toast: DoneToast | None = None) -> BackgroundJob:
        fps, width = int(self.settings.gif_fps), int(self.settings.gif_width)
        job = BackgroundJob(
            lambda progress: convert.make_gif(path, fps=fps, max_width=width, progress=progress),
            expected=(convert.ConvertError, FFmpegNotFound, OSError),
        )
        self._attach(
            job, toast,
            progress=lambda t, pct: t.set_gif_progress(pct),
            done=lambda t, gif: t.set_gif_done(gif),
            failed=lambda t, msg: t.set_gif_failed(msg),
            done_msg=lambda gif: (t("GIF hazır", "GIF ready"), str(gif)),
            fail_title=t("GIF yapılamadı", "Couldn't make GIF"),
        )
        return job

    def make_guide(self, path, toast: DoneToast | None = None) -> BackgroundJob:
        """Görüntüleri arka planda çıkar, sonra düzenleme penceresini aç."""
        job = BackgroundJob(
            lambda progress: guide.prepare_guide(path, progress=progress, **self._speech_options()),
            expected=(convert.ConvertError, FFmpegNotFound, OSError),
        )
        self._attach(
            job, toast,
            progress=lambda t, pct: t.set_guide_progress(pct),
            done=lambda t, draft: self._edit_guide(draft, t),
            failed=lambda t, msg: t.set_guide_failed(msg),
            done_msg=lambda draft: self._edit_guide(draft, None),
            fail_title=t("Rehber yapılamadı", "Couldn't make the guide"),
        )
        return job

    def _speech_options(self) -> dict:
        from ekran import transcribe

        s = self.settings
        if not s.speech:
            return {}
        if not transcribe.model_ready(s.speech_model):
            log.warning("Konuşma modeli indirilmemiş; rehber yazıya dökümsüz")
            return {}
        return {"speech_model": s.speech_model, "language": s.speech_language}

    def _edit_guide(self, draft: guide.GuideDraft, toast: DoneToast | None) -> None:
        from ekran.ui.guide_editor import GuideEditor

        editor = GuideEditor(draft)
        editor.setAttribute(Qt.WA_DeleteOnClose)
        self._guide_editors.append(editor)

        def finished(code: int) -> None:
            self._guide_editors.remove(editor)
            try:
                alive = toast is not None and toast.isVisible()
            except RuntimeError:  # bildirim kapanmış
                alive = False
            if code != QDialog.Accepted:
                if alive:
                    toast.set_guide_cancelled()
                return
            try:
                index = guide.write_guide(draft)
            except (convert.ConvertError, OSError) as e:
                if alive:
                    toast.set_guide_failed(str(e))
                else:
                    self.tray.showMessage(t("Rehber yapılamadı", "Couldn't make the guide"), str(e)[:400],
                                          QSystemTrayIcon.Warning, 10000)
                return
            if alive:
                toast.set_guide_done(index)
            else:
                open_file(index)

        editor.finished.connect(finished)
        editor.show()
        editor.raise_()
        editor.activateWindow()

    def _on_failed(self, message: str) -> None:
        log.error("Kayıt başarısız: %s", message)
        self.tray.showMessage(t("Kayıt başarısız", "Recording failed"), message[-400:], QSystemTrayIcon.Critical, 10000)
        # Tepsi bildirimi Windows'ta kapalı olabilir (Odak Yardımı vb.); hata gözden kaçmasın
        old = getattr(self, "_fail_box", None)
        if old is not None:
            old.close()
        box = self._fail_box = QMessageBox()
        box.setIcon(QMessageBox.Critical)
        box.setWindowTitle(t("ekran - kayıt başarısız", "ekran - recording failed"))
        box.setText(t("Kayıt yapılamadı; video dosyası oluşmadı.", "Recording failed; no video file was made."))
        box.setInformativeText(t(
            "Menüden Ses → Ses yok seçip yeniden deneyin. Sorun sürerse günlük dosyasını "
            "(ekran.log) bize gönderin.",
            "Choose Audio → No audio in the menu and try again. If it keeps happening, "
            "send us the log file (ekran.log)."))
        box.setDetailedText(message)
        log_btn = box.addButton(t("Günlük dosyasını göster", "Show log file"), QMessageBox.ActionRole)
        box.addButton(QMessageBox.Close)
        # ActionRole düğmesi kutuyu kapatır; yeterli (dosya Gezgin'de seçili açılır)
        log_btn.clicked.connect(lambda: reveal_in_explorer(config_dir() / "ekran.log"))
        box.setWindowModality(Qt.NonModal)
        box.show()
        _bring_to_front(box)
