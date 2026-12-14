"""Python çöp toplayıcısını yalnız ana (GUI) iş parçacığında çalıştırır.

Otomatik GC, o an nesne ayıran iş parçacığında çalışır. Döngüsel başvurulu bir Qt nesnesini arka plan
iş parçacığında (paylaşım, GIF, kayıt durdurma, ses) silerse `~QObject` bir Qt kilidini alıp GIL'i
bekler; ana iş parçacığı da GIL'i tutup aynı kilidi bekleyince uygulama kilitlenir ya da çöker.
PySide için bilinen çözüm: otomatik GC'yi kapat, eşikleri bir QTimer ile ana iş parçacığında denetle.
"""

from __future__ import annotations

import gc

from PySide6.QtCore import QObject, QTimer


def due_generation(count: tuple[int, int, int], threshold: tuple[int, int, int]) -> int | None:
    """Otomatik GC'nin bu sayımlarda toplayacağı kuşak; gerekmiyorsa None."""
    if threshold[0] == 0 or count[0] <= threshold[0]:
        return None
    if count[2] > threshold[2]:
        return 2
    if count[1] > threshold[1]:
        return 1
    return 0


class MainThreadGC(QObject):
    """Oluşturulduğu (ana) iş parçacığında GC'yi elle yürütür. `stop()` otomatiğe geri döner."""

    def __init__(self, interval_ms: int = 500, parent: QObject | None = None):
        super().__init__(parent)
        self._was_enabled = gc.isenabled()
        gc.disable()
        self.timer = QTimer(self)
        self.timer.setInterval(interval_ms)
        self.timer.timeout.connect(self.check)
        self.timer.start()

    def check(self) -> int | None:
        gen = due_generation(gc.get_count(), gc.get_threshold())
        if gen is not None:
            gc.collect(gen)
        return gen

    def stop(self) -> None:
        self.timer.stop()
        if self._was_enabled:
            gc.enable()
