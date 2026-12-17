"""Grafik arayüz giriş noktası: sistem tepsisinde çalışır."""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler

from ekran import __version__
from ekran.config import config_dir


def setup_logging() -> None:
    folder = config_dir()
    folder.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        folder / "ekran.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[handler])
    _enable_crash_trace(folder / "ekran-crash.log")


_crash_file = None  # faulthandler dosyayı açık ister


def _enable_crash_trace(path) -> None:
    """Yerel çökmede (ses/Qt/sürücü) Python iz kaydını dosyaya yaz; günlüğe düşmeyen çökmeler görünür olsun."""
    global _crash_file
    import faulthandler

    try:
        if path.exists() and path.stat().st_size > 200_000:
            path.unlink()
        _crash_file = open(path, "a", encoding="utf-8")  # noqa: SIM115
        faulthandler.enable(_crash_file, all_threads=True)
    except OSError:
        pass


def main() -> int:
    setup_logging()
    log = logging.getLogger("ekran")
    log.info("ekran %s başlıyor", __version__)

    from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

    app = QApplication(sys.argv)
    app.setApplicationName("ekran")
    app.setApplicationVersion(__version__)
    app.setQuitOnLastWindowClosed(False)  # pencere yok; tepside yaşar

    # Çöp toplama yalnız ana iş parçacığında: Qt nesneleri arka plan iş parçacığında silinmesin
    from ekran.ui.gcguard import MainThreadGC

    gc_guard = MainThreadGC(parent=app)

    # Tek kopya: zaten çalışıyorsa onu uyandır ve çık
    from ekran.ui.single import SingleInstance

    single = SingleInstance()
    if not single.acquire():
        return 0

    if not QSystemTrayIcon.isSystemTrayAvailable():
        from ekran.i18n import t

        QMessageBox.critical(None, "ekran", t("Sistem tepsisi bulunamadı.", "System tray not found."))
        return 1

    from ekran.ui.tray import TrayApp

    tray = TrayApp()
    single.activated.connect(tray.bring_forward)
    tray.show()
    code = app.exec()
    gc_guard.stop()
    single.release()
    log.info("ekran kapandı (%s)", code)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
