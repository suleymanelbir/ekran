"""Uzun süren işleri (GIF, bulanıklaştırma) arka planda çalıştırır; sonucu Qt sinyaliyle döndürür."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable

from PySide6.QtCore import QObject, Signal

from ekran.i18n import t

log = logging.getLogger(__name__)

# Süren işler. İş parçacığı sinyal yayarken QObject silinirse Qt çöker ya da kilitlenir
# (ör. işi başlatan pencere kapandı ve çöp toplandı). İş bitene kadar burada tutulur;
# bırakma, kuyruklu bağlantıyla ana iş parçacığında yapılır.
_RUNNING: set[QObject] = set()


def keep_alive(job: QObject, *finished_signals) -> None:
    """`job`'ı bitiş sinyallerinden biri ana iş parçacığına ulaşana kadar canlı tut."""
    _RUNNING.add(job)
    for sig in finished_signals:
        sig.connect(lambda *_: _RUNNING.discard(job))


def running_jobs() -> int:
    return len(_RUNNING)


class BackgroundJob(QObject):
    """`work(progress)` iş parçacığında çalışır; `progress(yüzde)` çağırabilir.

    Beklenen hatalar (`expected`) mesajıyla, diğerleri "Beklenmeyen hata" olarak `failed`'e gider.
    """

    progress = Signal(int)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, work: Callable[[Callable[[int], None]], object],
                 expected: tuple[type[BaseException], ...] = (RuntimeError, OSError)):
        super().__init__()
        self._work = work
        self._expected = expected
        self.running = False

    def start(self) -> None:
        if self.running:
            return
        self.running = True
        keep_alive(self, self.done, self.failed)
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        try:
            result = self._work(self.progress.emit)
        except self._expected as e:
            log.warning("İş başarısız: %s", e)
            self.running = False
            self.failed.emit(str(e))
            return
        except Exception as e:
            log.exception("İşte beklenmeyen hata")
            self.running = False
            self.failed.emit(t(f"Beklenmeyen hata: {e}", f"Unexpected error: {e}"))
            return
        self.running = False
        self.done.emit(result)
