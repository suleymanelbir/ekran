"""Kayıt denetleyicisi: başlat/durdur işlerini arka planda yapar, arayüzü dondurmaz.

Durumlar: idle → starting → recording → stopping → idle
Duraklatma: recording → pausing → paused → resuming → recording. FFmpeg'de duraklatma yok:
duraklatınca o parça kapatılır, sürdürünce aynı ayarlarla yeni parça başlar; durdurunca
parçalar yeniden kodlanmadan (-c copy) tek dosyada birleştirilir.
Recorder oluşturmak (yoklamalar) ve durdurmak (MP4'ün kapanması) birkaç saniye sürebilir;
ikisi de iş parçacığında çalışır, sonuç Qt sinyaliyle ana iş parçacığına döner.
"""

from __future__ import annotations

import dataclasses
import logging
import threading
import time
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

from ekran import convert, naming
from ekran.ffmpeg import FFmpegNotFound
from ekran.i18n import t
from ekran.recorder import Recorder, RecorderError, RecordOptions, RecordResult, probe
from ekran.recorder.engine import fallback_options

log = logging.getLogger(__name__)

IDLE, STARTING, RECORDING, STOPPING = "idle", "starting", "recording", "stopping"
PAUSING, PAUSED, RESUMING = "pausing", "paused", "resuming"
ACTIVE = (RECORDING, PAUSING, PAUSED, RESUMING)  # kayıt oturumu sürüyor
_ERRORS = (RecorderError, FFmpegNotFound, OSError, ValueError, convert.ConvertError)
# FFmpeg kayıt başladıktan sonra bu süre içinde kendiliğinden kapanırsa "başlayamadı" sayılır
# ve daha uyumlu ayarlarla yeniden denenir (bkz. fallback_options)
EARLY_EXIT_S = 10.0


def part_path(final: Path, n: int) -> Path:
    """n. parçanın geçici dosyası (son dosyanın yanında)."""
    return naming.unique(final.with_name(f"{final.stem}.parca{n}{final.suffix}"))


class RecordingController(QObject):
    state_changed = Signal(str)
    started = Signal(object)    # Recorder (oturumun ilk parçası)
    resumed = Signal(object)    # Recorder (sürdürülen parça)
    finished = Signal(object)   # RecordResult
    failed = Signal(str)

    # iş parçacığından ana iş parçacığına (kuyruklu bağlantı)
    _started_bg = Signal(object)
    _finished_bg = Signal(object)
    _failed_bg = Signal(str)
    _paused_bg = Signal(object)
    _resumed_bg = Signal(object)
    _resume_failed_bg = Signal(str)

    def __init__(self, make_recorder: Callable[[], Recorder] | None = None):
        super().__init__()
        self._make = make_recorder or (lambda: Recorder(RecordOptions()))
        self.state = IDLE
        self.recorder: Recorder | None = None
        self.started_at = 0.0
        self.mic_muted = False
        self._accum = 0.0                      # önceki parçaların süresi
        self._parts: list[RecordResult] = []   # kapanmış parçalar
        self._final: Path | None = None        # oturumun son dosyası
        self._session_make: Callable[[], Recorder] | None = None
        # Uyumluluk düzeyi (0: olağan). Bir kez yükselince uygulama kapanana kadar kalır;
        # sonraki kayıtlar doğrudan bu ayarlarla başlasın diye fabrika bunu okur (TrayApp.options).
        self.fallback = 0
        self._started_bg.connect(self._on_started)
        self._finished_bg.connect(self._on_finished)
        self._failed_bg.connect(self._on_failed)
        self._paused_bg.connect(self._on_paused)
        self._resumed_bg.connect(self._on_resumed)
        self._resume_failed_bg.connect(self._on_resume_failed)
        # FFmpeg kendiliğinden kapanırsa (hata, süre doldu) fark etmek için
        self._watch = QTimer(self)
        self._watch.setInterval(500)
        self._watch.timeout.connect(self._check_alive)

    @property
    def elapsed(self) -> float:
        """Kaydedilmiş toplam süre (duraklatılan aralıklar hariç)."""
        if self.state == RECORDING:
            return self._accum + time.monotonic() - self.started_at
        if self.state in (PAUSING, PAUSED, RESUMING):
            return self._accum
        return 0.0

    @property
    def paused(self) -> bool:
        return self.state in (PAUSING, PAUSED, RESUMING)

    def _set(self, state: str) -> None:
        self.state = state
        self.state_changed.emit(state)

    # --- komutlar --------------------------------------------------------

    def toggle(self) -> None:
        log.info("Başlat/durdur isteği (durum: %s)", self.state)
        if self.state == IDLE:
            self.start()
        elif self.state in (RECORDING, PAUSED):
            self.stop()
        # başlarken/dururken gelen basışlar yok sayılır

    def start(self, make: Callable[[], Recorder] | None = None) -> None:
        """Kaydı başlat. `make` verilirse bu kayıt için varsayılan fabrika yerine o kullanılır
        (ör. alan seçilerek başlatılan kayıt)."""
        if self.state != IDLE:
            return
        self._session_make = make or self._make
        self._parts, self._accum, self._final, self.mic_muted = [], 0.0, None, False
        self._set(STARTING)
        threading.Thread(target=self._start_worker, args=(self._session_make,), daemon=True).start()

    def stop(self) -> None:
        if self.state == PAUSED:
            log.info("Durdurma isteği (duraklatılmışken)")
            self._set(STOPPING)
            threading.Thread(target=self._stop_worker, args=(None,), daemon=True).start()
            return
        if self.state != RECORDING or not self.recorder:
            return
        log.info("Durdurma isteği")
        self._watch.stop()
        self._set(STOPPING)
        rec = self.recorder
        threading.Thread(target=self._stop_worker, args=(rec,), daemon=True).start()

    def toggle_pause(self) -> None:
        if self.state == RECORDING:
            self.pause()
        elif self.state == PAUSED:
            self.resume()

    def pause(self) -> None:
        if self.state != RECORDING or not self.recorder:
            return
        log.info("Duraklatma isteği")
        self._watch.stop()
        self._accum += time.monotonic() - self.started_at
        self._set(PAUSING)
        threading.Thread(target=self._pause_worker, args=(self.recorder,), daemon=True).start()

    def resume(self) -> None:
        if self.state != PAUSED or not self._final or not self._session_make:
            return
        log.info("Sürdürme isteği")
        self._set(RESUMING)
        target = part_path(self._final, len(self._parts) + 1)
        threading.Thread(target=self._resume_worker, args=(self._session_make, target, self.mic_muted),
                         daemon=True).start()

    def set_mic_muted(self, muted: bool) -> bool:
        rec = self.recorder
        if self.state != RECORDING or not rec or not rec.set_mic_muted(muted):
            return False
        self.mic_muted = muted  # sonraki parçalar da böyle başlasın
        return True

    def stop_blocking(self, timeout: float = 15) -> RecordResult | None:
        """Uygulama kapanırken: kaydı beklemeli bitir ki dosya bozulmasın."""
        rec = self.recorder if self.state == RECORDING else None
        if not rec and not (self.state == PAUSED and self._parts):
            return None
        try:
            return self._finish(rec, timeout)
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

    def _next_fallback(self, rec: Recorder) -> int | None:
        """Bu kayıt için denenebilecek sonraki uyumluluk düzeyi; kalmadıysa None."""
        opts, plan = getattr(rec, "opts", None), getattr(rec, "plan", None)
        if opts is None or plan is None:
            return None
        if self.fallback < 1 and (plan.backend != "gdigrab" or plan.encoder != probe.SW_ENCODER):
            return 1
        if self.fallback < 2 and plan.has_audio:
            return 2
        return None

    def _retry_worker(self, rec: Recorder) -> None:
        """FFmpeg başlar başlamaz kapandı: sonucu topla, hata ise daha uyumlu ayarlarla yeniden başlat."""
        try:
            result = self._finish(rec)
        except _ERRORS as e:
            error = str(e)
        else:
            self._finished_bg.emit(result)  # kısa ama sağlam kayıt (ör. süre doldu)
            return
        level = self._next_fallback(rec)
        if level is None:
            self._failed_bg.emit(error)
            return
        log.warning("Kayıt başlayamadı; uyumluluk düzeyi %d ile yeniden deneniyor. Hata:\n%s", level, error)
        self.fallback = level
        opts = fallback_options(dataclasses.replace(rec.opts, output=rec.output), level)
        ffmpeg = rec.ffmpeg

        def make() -> Recorder:
            return Recorder(opts, ffmpeg)

        try:
            new = make()
            new.warnings.append(
                t("Bu bilgisayarda kayıt olağan ayarlarla başlatılamadı; uyumlu kipe geçildi "
                  "(yazılım kodlayıcı, gdigrab). Ayrıntı günlük dosyasında.",
                  "Recording couldn't start with the usual settings on this PC; switched to "
                  "compatibility mode (software encoder, gdigrab). Details are in the log file.")
                if level == 1 else
                t("Bu bilgisayarda sesli kayıt başlatılamadı; kayıt SESSİZ sürüyor. "
                  "Ayrıntı günlük dosyasında.",
                  "Recording with audio couldn't start on this PC; recording continues WITHOUT "
                  "sound. Details are in the log file."))
            new.start()
        except _ERRORS as e:
            log.exception("Uyumlu ayarlarla da başlatılamadı")
            self._failed_bg.emit(f"{e}\n\n{error}")
            return
        self._session_make = make  # sürdürülen parçalar da bu ayarlarla başlasın
        self._started_bg.emit(new)

    def _stop_worker(self, rec: Recorder | None) -> None:
        try:
            result = self._finish(rec)
        except _ERRORS as e:
            log.exception("Kayıt durdurulamadı")
            self._failed_bg.emit(str(e))
            return
        self._finished_bg.emit(result)

    def _finish(self, rec: Recorder | None, timeout: float = 15) -> RecordResult:
        """Süren parçayı kapat; parça birden çoksa son dosyada birleştir."""
        parts = list(self._parts)
        if rec is not None:
            parts.append(rec.stop(timeout))
        if not parts:
            raise RecorderError(t("Kaydedilmiş parça yok.", "No recorded parts."))
        if len(parts) == 1 and (self._final is None or parts[0].path == self._final):
            return parts[0]
        final = self._final or parts[0].path
        try:
            convert.concat_videos([r.path for r in parts], final,
                                  outpoints=[r.cut_at for r in parts])
        except convert.ConvertError as e:
            where = ", ".join(r.path.name for r in parts)
            raise convert.ConvertError(
                t(f"Parçalar birleştirilemedi ({e}). Parçalar klasörde duruyor: {where}",
                  f"Couldn't join the parts ({e}). The parts are still in the folder: {where}")) from e
        for r in parts:
            try:
                r.path.unlink()
            except OSError:
                log.warning("Parça silinemedi: %s", r.path)
        frames = [r.frames for r in parts]
        first = parts[0]
        return dataclasses.replace(
            first, path=final, elapsed=sum(r.elapsed for r in parts),
            frames=sum(f for f in frames if f) if any(frames) else None,
            dropped=sum(r.dropped or 0 for r in parts), duplicated=sum(r.duplicated or 0 for r in parts),
            log="\n".join(r.log for r in parts),
        )

    def _pause_worker(self, rec: Recorder) -> None:
        try:
            result = rec.stop()
            if not self._parts:
                # ilk parça son dosyanın adıyla yazıldı; birleştirme oraya yazacak, kenara al
                part = part_path(result.path, 1)
                result.path.rename(part)
                result = dataclasses.replace(result, path=part)
        except _ERRORS as e:
            log.exception("Duraklatılamadı")
            if self._parts:  # önceki parçalar kaybolmasın: onlarla bitir
                self._resume_failed_bg.emit(t("Kayıt duraklatılamadı: ", "Couldn't pause recording: ") + str(e))
            else:
                self._failed_bg.emit(str(e))
            return
        self._paused_bg.emit((result, rec.output))

    def _resume_worker(self, make: Callable[[], Recorder], target: Path, muted: bool) -> None:
        try:
            rec = make()
            rec.output = target
            rec.opts = dataclasses.replace(rec.opts, output=target, mic_muted=muted)
            rec.mic_muted = muted
            rec.start()
        except _ERRORS as e:
            log.exception("Sürdürülemedi")
            self._resume_failed_bg.emit(t("Kayıt sürdürülemedi: ", "Couldn't resume recording: ") + str(e))
            return
        self._resumed_bg.emit(rec)

    # --- ana iş parçacığı ------------------------------------------------

    def _on_started(self, rec: Recorder) -> None:
        self.recorder = rec
        self.started_at = time.monotonic()
        log.info("Kayıt başladı: %s (%s)", rec.output, rec.plan)
        self._set(RECORDING)
        self._watch.start()
        self.started.emit(rec)

    def _on_paused(self, payload) -> None:
        result, output = payload
        if not self._parts:
            self._final = output
        self._parts.append(result)
        self.recorder = None
        log.info("Duraklatıldı (%d parça, %.1f sn)", len(self._parts), self._accum)
        self._set(PAUSED)

    def _on_resumed(self, rec: Recorder) -> None:
        self.recorder = rec
        self.started_at = time.monotonic()
        log.info("Sürdürüldü: %s", rec.output)
        self._set(RECORDING)
        self._watch.start()
        self.resumed.emit(rec)

    def _on_resume_failed(self, message: str) -> None:
        # Önceki parçalar kaybolmasın: elde olanla bitir
        self.recorder = None
        self.failed.emit(message)
        self._set(STOPPING)
        threading.Thread(target=self._stop_worker, args=(None,), daemon=True).start()

    def _on_finished(self, result: RecordResult) -> None:
        log.info("Kayıt bitti: %s, %s kare", result.path, result.frames)
        self.recorder = None
        self._parts, self._final = [], None
        self._set(IDLE)
        self.finished.emit(result)

    def _on_failed(self, message: str) -> None:
        self.recorder = None
        self._parts, self._final = [], None
        self._watch.stop()
        self._set(IDLE)
        self.failed.emit(message)

    def _check_alive(self) -> None:
        rec = self.recorder
        if self.state == RECORDING and rec and not rec.running:
            # FFmpeg kendi kendine kapandı; sonucu topla
            log.warning("FFmpeg kendiliğinden kapandı")
            self._watch.stop()
            early = not self._parts and time.monotonic() - self.started_at < EARLY_EXIT_S
            if early and self._next_fallback(rec) is not None:
                self._set(STARTING)
                threading.Thread(target=self._retry_worker, args=(rec,), daemon=True).start()
                return
            self._set(STOPPING)
            threading.Thread(target=self._stop_worker, args=(rec,), daemon=True).start()
