"""Sistem tepsisi uygulaması: simge, menü, kısayol, kayıt çubuğu ve bitti bildirimi."""

from __future__ import annotations

import logging

from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QAction, QGuiApplication
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from ekran.config import Settings
from ekran.recorder import Recorder, RecordOptions, RecordResult
from ekran.ui import theme
from ekran.ui.controller import IDLE, RECORDING, STARTING, STOPPING, RecordingController
from ekran.ui.hotkey import GlobalHotkey
from ekran.ui.notify import DoneToast, open_file
from ekran.ui.overlay import RecordingBar, format_elapsed

log = logging.getLogger(__name__)


class TrayApp(QObject):
    def __init__(self, settings: Settings | None = None):
        super().__init__()
        self.settings = settings or Settings()
        self.ctrl = RecordingController(self._make_recorder)
        self._shown_warnings: set[str] = set()
        self._toast: DoneToast | None = None

        # simge ve menü
        self.tray = QSystemTrayIcon(theme.tray_icon(False))
        self.menu = QMenu()
        theme.style_menu(self.menu)
        self.act_toggle = QAction(self.menu)
        self.act_toggle.triggered.connect(self.ctrl.toggle)
        self.menu.addAction(self.act_toggle)
        self.menu.addSeparator()
        act_folder = QAction("Kayıt klasörünü aç", self.menu)
        act_folder.setIcon(theme.glyph("folder"))
        act_folder.triggered.connect(self.open_folder)
        self.menu.addAction(act_folder)
        self.menu.addSeparator()
        act_quit = QAction("Çık", self.menu)
        act_quit.triggered.connect(self.quit)
        self.menu.addAction(act_quit)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self._on_tray_activated)

        # kısayol
        self.hotkey = GlobalHotkey(self.settings.hotkey)
        self.hotkey.activated.connect(self.ctrl.toggle)

        # kayıt çubuğu
        self.bar = RecordingBar(self.settings.hotkey)
        self.bar.stop_clicked.connect(self._on_bar_stop)
        self._tick = QTimer(self)
        self._tick.setInterval(250)
        self._tick.timeout.connect(self._update_elapsed)

        self.ctrl.state_changed.connect(self._on_state)
        self.ctrl.started.connect(self._on_started)
        self.ctrl.finished.connect(self._on_finished)
        self.ctrl.failed.connect(self._on_failed)
        self._on_state(IDLE)

    def _make_recorder(self) -> Recorder:
        return Recorder(RecordOptions())

    # --- yaşam döngüsü ---------------------------------------------------

    def show(self) -> None:
        self.tray.show()
        if not self.hotkey.register():
            self.tray.showMessage(
                "ekran",
                f"{self.settings.hotkey} kısayolu başka bir uygulama tarafından kullanılıyor. "
                "Kaydı tepsi simgesinden başlatabilirsin.",
                QSystemTrayIcon.Warning,
            )
        else:
            self.tray.showMessage(
                "ekran hazır",
                f"Kaydı başlatmak/durdurmak için {self.settings.hotkey} "
                "ya da tepsi simgesine tıkla.",
                theme.tray_icon(False),
                4000,
            )
        # Yoklamaları (monitörler, ddagrab, kodlayıcı) önceden yap: ilk kayıt hızlı başlasın
        QTimer.singleShot(0, self._prewarm)

    def _prewarm(self) -> None:
        import threading

        def work():
            try:
                Recorder(RecordOptions())
            except Exception:
                log.warning("Ön yoklama başarısız", exc_info=True)

        threading.Thread(target=work, daemon=True).start()

    def quit(self) -> None:
        if self.ctrl.state == RECORDING:
            self.bar.set_saving()
            QApplication.processEvents()
            result = self.ctrl.stop_blocking()
            if result:
                log.info("Kapanışta kayıt kaydedildi: %s", result.path)
        self.hotkey.unregister()
        self.tray.hide()
        QApplication.quit()

    # --- eylemler --------------------------------------------------------

    def open_folder(self) -> None:
        folder = self.settings.output_dir
        folder.mkdir(parents=True, exist_ok=True)
        open_file(folder)

    def _on_bar_stop(self) -> None:
        log.info("Kayıt çubuğundan durdur")
        self.ctrl.stop()

    def _on_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.Trigger:  # sol tık
            log.info("Tepsi simgesine tıklandı")
            self.ctrl.toggle()

    # --- durum -----------------------------------------------------------

    def _on_state(self, state: str) -> None:
        hk = self.settings.hotkey
        recording = state in (RECORDING, STOPPING)
        self.tray.setIcon(theme.tray_icon(recording))
        if state == IDLE:
            self.act_toggle.setText(f"Kaydı başlat\t{hk}")
            self.act_toggle.setIcon(theme.glyph("record", theme.RECORD))
            self.act_toggle.setEnabled(True)
            self.tray.setToolTip(f"ekran - tıkla ya da {hk}: kaydı başlat")
            self._tick.stop()
            self.bar.hide()
        elif state == STARTING:
            self.act_toggle.setText("Başlatılıyor…")
            self.act_toggle.setEnabled(False)
            self.tray.setToolTip("ekran - kayıt başlatılıyor")
            self.bar.set_starting()
            self.bar.place_top_center(QGuiApplication.primaryScreen().geometry())
            self.bar.show()
        elif state == RECORDING:
            self.act_toggle.setText(f"Kaydı durdur\t{hk}")
            self.act_toggle.setIcon(theme.glyph("stop", theme.RECORD))
            self.act_toggle.setEnabled(True)
            self._tick.start()
        elif state == STOPPING:
            self.act_toggle.setText("Kaydediliyor…")
            self.act_toggle.setEnabled(False)
            self.tray.setToolTip("ekran - dosya yazılıyor")
            self._tick.stop()
            self.bar.set_saving()

    def _update_elapsed(self) -> None:
        e = self.ctrl.elapsed
        self.bar.set_recording(e)
        self.tray.setToolTip(f"ekran - kaydediliyor {format_elapsed(e)}")

    def _on_started(self, rec: Recorder) -> None:
        # Çubuğu kaydedilen monitöre taşı (Qt ekran adı = \\.\DISPLAYn)
        screen = QGuiApplication.primaryScreen()
        if rec.monitor:
            for s in QGuiApplication.screens():
                if s.name() == rec.monitor.device:
                    screen = s
                    break
        self.bar.set_recording(0)
        self.bar.place_top_center(screen.geometry())
        new = [w for w in rec.warnings if w not in self._shown_warnings]
        if new:
            # Aynı uyarıyı her kayıtta tekrar gösterme
            self._shown_warnings.update(new)
            self.tray.showMessage("ekran", "\n".join(new), QSystemTrayIcon.Information, 8000)

    def _on_finished(self, result: RecordResult) -> None:
        duration = result.frames / result.plan.fps if result.frames else None
        if self._toast:
            self._toast.close()
        self._toast = DoneToast(result.path, duration)
        self._toast.destroyed.connect(lambda *_: setattr(self, "_toast", None))
        self._toast.popup()

    def _on_failed(self, message: str) -> None:
        self.tray.showMessage("Kayıt başarısız", message[-400:], QSystemTrayIcon.Critical, 10000)
