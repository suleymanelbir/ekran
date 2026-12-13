"""Kayıt denetleyicisi: başlat/durdur işlerini arka planda yapar, arayüzü dondurmaz.

Durumlar: idle → starting → recording → stopping → idle
Recorder oluşturmak (yoklamalar) ve durdurmak (MP4'ün kapanması) birkaç saniye sürebilir;
ikisi de iş parçacığında çalışır, sonuç Qt sinyaliyle ana iş parçacığına döner.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

from PySide6.QtCore import QObject, QTimer, Signal

from ekran.ffmpeg import FFmpegNotFound
from ekran.recorder import Recorder, RecorderError, RecordOptions, RecordResult

log = logging.getLogger(__name__)

IDLE, STARTING, RECORDING, STOPPING = "idle", "starting", "recording", "stopping"
_ERRORS = (RecorderError, FFmpegNotFound, OSError, ValueError)


class RecordingController(QObject):
    state_changed = Signal(str)
    started = Signal(object)    # Recorder
    finished = Signal(object)   # RecordResult
    failed = Signal(str)

    # iş parçacığından ana iş parçacığına (kuyruklu bağlantı)
    _started_bg = Signal(object)
    _finished_bg = Signal(object)
    _failed_bg = Signal(str)

    def __init__(self, make_recorder: Callable[[], Recorder] | None = None):
        super().__init__()
        self._make = make_recorder or (lambda: Recorder(RecordOptions()))
        self.state = IDLE
        self.recorder: Recorder | None = None
        self.started_at = 0.0
        self._started_bg.connect(self._on_started)
        self._finished_bg.connect(self._on_finished)
        self._failed_bg.connect(self._on_failed)
        # FFmpeg kendiliğinden kapanırsa (hata, süre doldu) fark etmek için
        self._watch = QTimer(self)
        self._watch.setInterval(500)
        self._watch.timeout.connect(self._check_alive)

    @property
    def elapsed(self) -> float:
        return time.monotonic() - self.started_at if self.state == RECORDING else 0.0

    def _set(self, state: str) -> None:
        self.state = state
        self.state_changed.emit(state)

    # --- komutlar --------------------------------------------------------

    def toggle(self) -> None:
        log.info("Başlat/durdur isteği (durum: %s)", self.state)
        if self.state == IDLE:
            self.start()
        elif self.state == RECORDING:
            self.stop()
        # başlarken/dururken gelen basışlar yok sayılır

    def start(self, make: Callable[[], Recorder] | None = None) -> None:
        """Kaydı başlat. `make` verilirse bu kayıt için varsayılan fabrika yerine o kullanılır
        (ör. alan seçilerek başlatılan kayıt)."""
        if self.state != IDLE:
            return
        self._set(STARTING)
        threading.Thread(target=self._start_worker, args=(make or self._make,), daemon=True).start()

    def stop(self) -> None:
        if self.state != RECORDING or not self.recorder:
            return
        log.info("Durdurma isteği")
        self._watch.stop()
        self._set(STOPPING)
        rec = self.recorder
        threading.Thread(target=self._stop_worker, args=(rec,), daemon=True).start()

    def stop_blocking(self, timeout: float = 15) -> RecordResult | None:
        """Uygulama kapanırken: kaydı beklemeli bitir ki dosya bozulmasın."""
        if self.state == RECORDING and self.recorder:
            try:
                return self.recorder.stop(timeout)
            except _ERRORS:
                log.exception("Kapanışta kayıt durdurulamadı")
        return None

    # --- iş parçacıkları -------------------------------------------------

    def _start_worker(self, make: Callable[[], Recorder]) -> None:
        try:
            rec = make()
            rec.start()
        except _ERRORS as e:
            log.exception("Kayıt başlatılamadı")
            self._failed_bg.emit(str(e))
            return
        self._started_bg.emit(rec)

    def _stop_worker(self, rec: Recorder) -> None:
        try:
            result = rec.stop()
        except _ERRORS as e:
            log.exception("Kayıt durdurulamadı")
            self._failed_bg.emit(str(e))
            return
        self._finished_bg.emit(result)

    # --- ana iş parçacığı ------------------------------------------------

    def _on_started(self, rec: Recorder) -> None:
        self.recorder = rec
        self.started_at = time.monotonic()
        log.info("Kayıt başladı: %s (%s)", rec.output, rec.plan)
        self._set(RECORDING)
        self._watch.start()
        self.started.emit(rec)

    def _on_finished(self, result: RecordResult) -> None:
        log.info("Kayıt bitti: %s, %s kare", result.path, result.frames)
        self.recorder = None
        self._set(IDLE)
        self.finished.emit(result)

    def _on_failed(self, message: str) -> None:
        self.recorder = None
        self._watch.stop()
        self._set(IDLE)
        self.failed.emit(message)

    def _check_alive(self) -> None:
        rec = self.recorder
        if self.state == RECORDING and rec and not rec.running:
            # FFmpeg kendi kendine kapandı; sonucu topla
            log.warning("FFmpeg kendiliğinden kapandı")
            self._watch.stop()
            self._set(STOPPING)
            threading.Thread(target=self._stop_worker, args=(rec,), daemon=True).start()
