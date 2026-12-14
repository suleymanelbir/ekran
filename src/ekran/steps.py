"""Kayıt sırasındaki tıklamaları ve kısayolları videonun zamanıyla birlikte saklar.

Kayıt bitince videonun yanına `<video>.steps.json` yazılır; `ekran.guide` bundan adım adım
rehber üretir. Yalnız tıklamalar ve kısayollar (Ctrl/Alt/Win ile, Enter, Esc…) kaydedilir:
düz yazılan metin (parolalar dahil) hiçbir zaman dosyaya girmez.
"""

from __future__ import annotations

import json
import logging
import queue
import sys
import threading
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

log = logging.getLogger(__name__)

SCHEMA = 1
SUFFIX = ".steps.json"

# Tek başına adım sayılan tuşlar (kısayol olmadan)
STEP_KEYS = {"Enter", "Esc", "Tab", "Del", *(f"F{i}" for i in range(1, 25))}
STRONG_MODS = ("Ctrl + ", "Alt + ", "Win + ")


@dataclass
class StepEvent:
    t: float                     # videodaki saniye
    kind: str                    # click | key
    button: str = ""             # left | right | middle
    x: float | None = None       # yakalanan alana göre 0–1
    y: float | None = None
    key: str = ""                # "Ctrl + S", "Enter"
    window: str = ""             # ön plandaki pencerenin başlığı
    name: str = ""               # tıklanan öğenin adı ("Kaydet"); bkz. a11y.py
    role: str = ""               # öğenin türü (button, menuitem, tab…)


@dataclass
class StepLog:
    """Olay toplayıcı.

    clock: videonun o anki saniyesi; duraklatılmışsa None (olay atılır).
    area: yakalanan alan, fiziksel piksel (x, y, genişlik, yükseklik); None ise konum yazılmaz.
    """

    clock: Callable[[], float | None]
    area: tuple[int, int, int, int] | None = None
    title: Callable[[], str] | None = None
    # (x, y) → a11y.Element; arka planda, kayıt akışını bekletmeden çağrılır
    describe: Callable[[int, int], object] | None = None
    events: list[StepEvent] = field(default_factory=list)
    _jobs: queue.Queue | None = field(default=None, repr=False)
    _worker: threading.Thread | None = field(default=None, repr=False)

    def _lookup(self, ev: StepEvent, px: int, py: int) -> None:
        if self.describe is None:
            return
        if self._worker is None:
            self._jobs = queue.Queue()
            self._worker = threading.Thread(target=self._work, daemon=True)
            self._worker.start()
        self._jobs.put((ev, px, py))

    def _work(self) -> None:
        from ekran import a11y

        com = a11y.com_init()
        try:
            while (job := self._jobs.get()) is not None:
                ev, px, py = job
                try:
                    el = self.describe(px, py)
                except Exception:  # bir öğe okunamazsa rehber yine çıksın
                    log.debug("Öğe adı okunamadı", exc_info=True)
                    el = None
                if el is not None:
                    ev.name, ev.role = el.name, el.role
                self._jobs.task_done()
            self._jobs.task_done()
        finally:
            if com:
                a11y.com_uninit()

    def finish(self, timeout: float = 3.0) -> None:
        """Bekleyen ad sorgularını bitir (kaydetmeden önce)."""
        if self._worker is None:
            return
        self._jobs.put(None)
        self._worker.join(timeout)
        self._worker = None

    def _window(self) -> str:
        if not self.title:
            return ""
        try:
            return self.title()[:120]
        except OSError:
            return ""

    def add_click(self, px: int, py: int, button: str) -> StepEvent | None:
        now = self.clock()
        if now is None:
            return None
        x = y = None
        if self.area:
            ax, ay, aw, ah = self.area
            if not (ax <= px < ax + aw and ay <= py < ay + ah):
                return None  # kaydedilmeyen yere tıklandı: videoda görünmez
            x, y = round((px - ax) / aw, 4), round((py - ay) / ah, 4)
        ev = StepEvent(round(now, 3), "click", button=button, x=x, y=y, window=self._window())
        self.events.append(ev)
        self._lookup(ev, px, py)
        return ev

    def add_key(self, text: str) -> StepEvent | None:
        if not is_step_key(text):
            return None
        now = self.clock()
        if now is None:
            return None
        ev = StepEvent(round(now, 3), "key", key=text, window=self._window())
        self.events.append(ev)
        return ev

    def save(self, video: Path) -> Path | None:
        """Olay yoksa hiçbir şey yazmaz."""
        self.finish()
        if not self.events:
            return None
        path = sidecar(video)
        data = {"schema": SCHEMA, "video": video.name,
                "events": [asdict(e) for e in self.events]}
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        log.info("Adımlar kaydedildi: %s (%d olay)", path, len(self.events))
        return path


def is_step_key(text: str) -> bool:
    """Kısayol mu (Ctrl/Alt/Win ile) ya da tek başına adım sayılan bir tuş mu?"""
    return text in STEP_KEYS or any(m in text for m in STRONG_MODS)


def sidecar(video: Path) -> Path:
    return video.with_name(video.stem + SUFFIX)


def load(path: Path) -> list[StepEvent]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != SCHEMA:
        raise ValueError(f"steps schema {data.get('schema')!r}")
    known = set(StepEvent.__dataclass_fields__)
    return [StepEvent(**{k: v for k, v in e.items() if k in known}) for e in data.get("events", [])]


def follow_rename(old: Path, new: Path) -> None:
    """Video yeniden adlandırılınca yan dosyayı da taşı."""
    src = sidecar(old)
    if src.exists() and old != new:
        try:
            src.replace(sidecar(new))
        except OSError:
            log.warning("Adım dosyası taşınamadı: %s", src, exc_info=True)


def foreground_title() -> str:
    """Ön plandaki pencerenin başlığı (yalnız Windows)."""
    if sys.platform != "win32":
        return ""
    import ctypes

    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    n = user32.GetWindowTextLengthW(hwnd)
    if n <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def window_rect(title: str) -> tuple[int, int, int, int] | None:
    """Başlığı verilen pencerenin fiziksel dikdörtgeni (pencere kaydı için)."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    hwnd = user32.FindWindowW(None, title)
    if not hwnd:
        return None
    r = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(r)):
        return None
    return r.left, r.top, r.right - r.left, r.bottom - r.top
