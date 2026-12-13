import os

import pytest

# Arayüz testleri ekranda pencere açmasın
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture
def wait_until(qapp):
    """Qt olaylarını işleyerek koşulun doğru olmasını bekle."""
    import time

    def _wait(cond, timeout=5.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            qapp.processEvents()
            if cond():
                return True
            time.sleep(0.01)
        return cond()

    return _wait
