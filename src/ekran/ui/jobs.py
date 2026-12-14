"""Uzun süren işleri (GIF, bulanıklaştırma) arka planda çalıştırır; sonucu Qt sinyaliyle döndürür."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable

from PySide6.QtCore import QObject, Signal

log = logging.getLogger(__name__)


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
            self.failed.emit(f"Beklenmeyen hata: {e}")
            return
        self.running = False
        self.done.emit(result)
