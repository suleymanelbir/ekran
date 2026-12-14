"""Çöp toplamanın yalnız ana iş parçacığında yapılması."""

from __future__ import annotations

import gc
import threading

from ekran.ui.gcguard import MainThreadGC, due_generation


def test_due_generation_matches_automatic_rules():
    th = (700, 10, 10)
    assert due_generation((5, 0, 0), th) is None
    assert due_generation((701, 0, 0), th) == 0
    assert due_generation((701, 11, 0), th) == 1
    assert due_generation((701, 11, 11), th) == 2
    assert due_generation((5000, 0, 0), (0, 10, 10)) is None  # eşik 0: GC kapalı demek


def test_guard_disables_and_restores(qapp):
    was = gc.isenabled()
    gc.enable()
    try:
        g = MainThreadGC()
        assert not gc.isenabled() and g.timer.isActive()
        g.stop()
        assert gc.isenabled()
    finally:
        if not was:
            gc.disable()


def test_cycles_collected_on_main_thread_only(qapp):
    """Arka plan iş parçacığında döngü üretmek orada GC tetiklememeli; ana iş parçacığında toplanmalı."""
    from PySide6.QtCore import QObject

    g = MainThreadGC()
    seen: list[str] = []

    class Cyclic(QObject):
        def __init__(self):
            super().__init__()
            self.me = self  # döngü: yalnız GC toplar

        def __del__(self):
            seen.append(threading.current_thread().name)

    def churn():
        for _ in range(3000):
            Cyclic()

    t = threading.Thread(target=churn, name="arka")
    t.start()
    t.join(30)
    assert "arka" not in seen
    while g.check() is not None:
        pass
    gc.collect()
    assert seen and set(seen) == {threading.main_thread().name}
    g.stop()
