"""Paylaşım işini arka planda yürütür; ilerleme ve sonucu Qt sinyaliyle bildirir."""

from __future__ import annotations

import dataclasses
import logging
import threading
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from ekran import share
from ekran.config import Settings
from ekran.i18n import t
from ekran.share.webhook import ShareError
from ekran.ui.jobs import keep_alive

log = logging.getLogger(__name__)


def share_ready(settings: Settings) -> bool:
    """Paylaşım açık ve seçili hedefin ayarları girilmiş mi."""
    return share.ready(settings)


class ShareJob(QObject):
    progress = Signal(int)     # yüzde (0-100)
    done = Signal(object)      # ShareResult
    failed = Signal(str)

    def __init__(self, settings: Settings, path: Path, duration: float | None = None):
        super().__init__()
        self.settings = dataclasses.replace(settings)  # iş sürerken ayar değişse de etkilenmesin
        self.path = Path(path)
        self.duration = duration
        self.running = False
        self._last_pct = -1

    def start(self) -> None:
        if self.running:
            return
        self.running = True
        self._last_pct = -1
        keep_alive(self, self.done, self.failed)
        threading.Thread(target=self._work, daemon=True).start()

    def _on_progress(self, sent: int, total: int) -> None:
        pct = min(100, sent * 100 // max(1, total))
        if pct != self._last_pct:
            self._last_pct = pct
            self.progress.emit(pct)

    def _work(self) -> None:
        try:
            result = share.upload(self.settings, self.path, self.duration, self._on_progress)
        except ShareError as e:
            log.warning("Paylaşım başarısız: %s", e)
            self.running = False
            self.failed.emit(str(e))
            return
        except Exception as e:  # beklenmeyen: arayüz takılı kalmasın
            log.exception("Paylaşımda beklenmeyen hata")
            self.running = False
            self.failed.emit(t(f"Beklenmeyen hata: {e}", f"Unexpected error: {e}"))
            return
        self.running = False
        self.done.emit(result)


class TestJob(QObject):
    """Ayarlar penceresindeki 'Bağlantıyı dene' düğmesi (hiçbir dosya yazmaz)."""

    done = Signal(str)    # kullanıcıya gösterilecek metin
    failed = Signal(str)

    def __init__(self, settings: Settings):
        super().__init__()
        self.settings = dataclasses.replace(settings)

    def start(self) -> None:
        keep_alive(self, self.done, self.failed)
        threading.Thread(target=self._work, daemon=True).start()

    def _work(self) -> None:
        try:
            text = share.check(self.settings)
        except ShareError as e:
            self.failed.emit(str(e))
            return
        except Exception as e:
            log.exception("Bağlantı denemesinde beklenmeyen hata")
            self.failed.emit(t(f"Beklenmeyen hata: {e}", f"Unexpected error: {e}"))
            return
        self.done.emit(text)
