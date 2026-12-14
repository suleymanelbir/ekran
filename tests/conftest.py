import faulthandler
import gc
import os
import tempfile
from pathlib import Path

import pytest

# Arayüz testleri ekranda pencere açmasın
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# Testler Türkçe metinleri denetler; İngilizce test_i18n.py'de ayrıca denenir
os.environ["EKRAN_LANG"] = "tr"


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    from ekran.ui.gcguard import MainThreadGC

    app = QApplication.instance() or QApplication([])
    # Uygulamadaki gibi: GC yalnız ana iş parçacığında (testlerin arka plan iş parçacıkları
    # Qt nesnesi silip kilitlenmesin). Her testten sonra da ana iş parçacığında toplanır.
    guard = MainThreadGC(parent=app)
    yield app
    guard.stop()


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


@pytest.fixture(autouse=True)
def _no_network_update_check(monkeypatch):
    """Testler GitHub'a gerçek istek atmasın (TrayApp açılışta sürüm denetimi zamanlar)."""
    from ekran import update

    def offline(*_a, **_k):
        raise update.UpdateError("testte ağ kapalı")

    monkeypatch.setattr(update, "fetch_latest", offline)


@pytest.fixture(autouse=True)
def _watchdog():
    """Takılan test tüm turu asmasın: 60 sn'yi aşarsa yığın dökümü yazıp süreci bitir."""
    # pytest stderr'i yakaladığı için döküm ayrı dosyaya: %TEMP%\ekran-test-takilma.log
    with open(Path(tempfile.gettempdir()) / "ekran-test-takilma.log", "w") as f:
        faulthandler.dump_traceback_later(60, exit=True, file=f)
        yield
        faulthandler.cancel_dump_traceback_later()
    gc.collect()
