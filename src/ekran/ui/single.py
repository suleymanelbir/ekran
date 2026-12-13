"""Tek kopya: uygulama ikinci kez açılınca yeni tepsi simgesi açmaz, çalışan kopyayı uyandırır.

Çalışan kopya kullanıcıya özel adlı bir yerel kanal (QLocalServer) dinler. Yeni açılan süreç
önce bu kanala bağlanmayı dener; bağlanırsa "show" gönderip kapanır.
"""

from __future__ import annotations

import getpass
import hashlib
import logging
import sys

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

log = logging.getLogger(__name__)

MESSAGE = b"show\n"
CONNECT_TIMEOUT_MS = 500


def server_name(app: str = "ekran") -> str:
    """Kullanıcıya özel kanal adı (aynı makinedeki başka kullanıcının kopyasına karışmasın)."""
    try:
        user = getpass.getuser()
    except (OSError, KeyError):
        user = "?"
    digest = hashlib.sha1(user.lower().encode("utf-8")).hexdigest()[:12]
    return f"{app}-{digest}"


def _allow_foreground() -> None:
    # Çalışan kopya penceresini öne alabilsin (Windows odak çalma kuralı)
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.user32.AllowSetForegroundWindow(-1)  # ASFW_ANY
        except (OSError, AttributeError):
            pass


def notify_running(name: str) -> bool:
    """Çalışan kopya varsa ona haber ver ve True döndür."""
    sock = QLocalSocket()
    sock.connectToServer(name)
    if not sock.waitForConnected(CONNECT_TIMEOUT_MS):
        return False
    _allow_foreground()
    sock.write(MESSAGE)
    sock.flush()
    sock.waitForBytesWritten(CONNECT_TIMEOUT_MS)
    sock.disconnectFromServer()
    return True


class SingleInstance(QObject):
    """İlk kopya `acquire()` ile kanalı alır; sonrakilerin isteği `activated` sinyaliyle gelir."""

    activated = Signal()

    def __init__(self, name: str | None = None, parent: QObject | None = None):
        super().__init__(parent)
        self.name = name or server_name()
        self.server: QLocalServer | None = None

    def acquire(self) -> bool:
        """Bu süreç ilk kopyaysa True. Değilse çalışan kopyaya haber verilmiştir."""
        if notify_running(self.name):
            log.info("ekran zaten çalışıyor; mevcut kopya öne getirildi")
            return False
        server = QLocalServer(self)
        server.setSocketOptions(QLocalServer.UserAccessOption)
        if not server.listen(self.name):
            # Çöken bir kopyadan kalmış kanal olabilir: temizleyip yeniden dene
            QLocalServer.removeServer(self.name)
            if not server.listen(self.name):
                log.warning("Tek kopya kanalı açılamadı: %s", server.errorString())
                return True  # kanal olmadan da çalış
        server.newConnection.connect(self._on_connection)
        self.server = server
        return True

    def _on_connection(self) -> None:
        while self.server and self.server.hasPendingConnections():
            sock = self.server.nextPendingConnection()
            state = {"buf": b"", "done": False, "closed": False}

            def read(s=sock, st=state) -> None:
                if st["done"]:
                    return
                try:
                    st["buf"] += bytes(s.readAll())
                except RuntimeError:  # Qt nesnesi silinmiş
                    st["done"] = True
                    return
                if MESSAGE in st["buf"]:
                    st["done"] = True
                    self.activated.emit()

            def closed(s=sock, st=state) -> None:
                # Silinirken de bir kez daha geliyor; yalnız ilkinde işle
                if st["closed"]:
                    return
                st["closed"] = True
                read()  # gönderen yazıp hemen kapatıyor: kalan veriyi kopuşta oku
                try:
                    s.deleteLater()
                except RuntimeError:  # sunucuyla birlikte zaten silinmiş (kapanışta)
                    pass

            sock.readyRead.connect(read)
            sock.disconnected.connect(closed)
            read()

    def release(self) -> None:
        if self.server:
            self.server.close()
            self.server = None
