"""Paylaşım işini arka planda yürütür; ilerleme ve sonucu Qt sinyaliyle bildirir."""

from __future__ import annotations

import logging
import threading
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from ekran.config import Settings
from ekran.share.webhook import ShareError, ShareResult, send_test, send_video

log = logging.getLogger(__name__)


def share_ready(settings: Settings) -> bool:
    """Paylaşım açık ve adres girilmiş mi."""
    return settings.share_enabled and bool(settings.webhook_url.strip())


class ShareJob(QObject):
    progress = Signal(int)     # yüzde (0-100)
    done = Signal(object)      # ShareResult
    failed = Signal(str)

    def __init__(self, settings: Settings, path: Path, duration: float | None = None):
        super().__init__()
        self.url = settings.webhook_url
        self.token = settings.webhook_token
        self.path = Path(path)
        self.duration = duration
        self.running = False
        self._last_pct = -1

    def start(self) -> None:
        if self.running:
            return
        self.running = True
        self._last_pct = -1
        threading.Thread(target=self._work, daemon=True).start()

    def _on_progress(self, sent: int, total: int) -> None:
        pct = min(100, sent * 100 // max(1, total))
        if pct != self._last_pct:
            self._last_pct = pct
            self.progress.emit(pct)

    def _work(self) -> None:
        try:
            result = send_video(self.url, self.path, self.token, self.duration, self._on_progress)
        except ShareError as e:
            log.warning("Paylaşım başarısız: %s", e)
            self.running = False
            self.failed.emit(str(e))
            return
        except Exception as e:  # beklenmeyen: arayüz takılı kalmasın
            log.exception("Paylaşımda beklenmeyen hata")
            self.running = False
            self.failed.emit(f"Beklenmeyen hata: {e}")
            return
        self.running = False
        self.done.emit(result)


class TestJob(QObject):
    """Ayarlar penceresindeki 'Dene' düğmesi."""

    done = Signal(object)   # ShareResult
    failed = Signal(str)

    def __init__(self, url: str, token: str):
        super().__init__()
        self.url, self.token = url, token

    def start(self) -> None:
        threading.Thread(target=self._work, daemon=True).start()

    def _work(self) -> None:
        try:
            result: ShareResult = send_test(self.url, self.token)
        except ShareError as e:
            self.failed.emit(str(e))
            return
        except Exception as e:
            log.exception("Webhook denemesinde beklenmeyen hata")
            self.failed.emit(f"Beklenmeyen hata: {e}")
            return
        self.done.emit(result)
