"""Kayıt sonrası dönüştürmeler (FFmpeg ile): GIF, bulanıklaştırma.

Hepsi `run_ffmpeg` üzerinden çalışır: `-progress pipe:1` çıktısından yüzde hesaplanır,
hata olursa FFmpeg'in son satırları ConvertError'a konur.
"""

from __future__ import annotations

import logging
import re
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from ekran.ffmpeg import find_ffmpeg

log = logging.getLogger(__name__)

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

GIF_FPS = 10
GIF_MAX_WIDTH = 960


class ConvertError(RuntimeError):
    pass


@dataclass(frozen=True)
class MediaInfo:
    duration: float | None
    width: int | None
    height: int | None


def probe(src: Path, ffmpeg: Path | None = None) -> MediaInfo:
    """Süre ve boyut (ffprobe gerektirmez: `ffmpeg -i` çıktısından)."""
    exe = ffmpeg or find_ffmpeg()
    out = subprocess.run(
        [str(exe), "-hide_banner", "-i", str(src)],
        check=False, capture_output=True, text=True, encoding="utf-8", errors="replace",
        creationflags=_NO_WINDOW, timeout=30,
    ).stderr
    duration = None
    if m := re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", out):
        h, mi, s = m.groups()
        duration = int(h) * 3600 + int(mi) * 60 + float(s)
    width = height = None
    if m := re.search(r"Video: .*?, (\d{2,5})x(\d{2,5})", out):
        width, height = int(m.group(1)), int(m.group(2))
    return MediaInfo(duration, width, height)


def unique_path(path: Path) -> Path:
    """Varsa ad_2, ad_3… dene; var olan dosyanın üstüne yazma."""
    if not path.exists():
        return path
    n = 2
    while True:
        cand = path.with_name(f"{path.stem}_{n}{path.suffix}")
        if not cand.exists():
            return cand
        n += 1


def run_ffmpeg(
    args: Sequence[str],
    duration: float | None,
    progress: Callable[[int], None] | None = None,
    ffmpeg: Path | None = None,
) -> None:
    """FFmpeg'i çalıştır; `progress(yüzde)` çağırır. Başarısızsa ConvertError."""
    exe = ffmpeg or find_ffmpeg()
    cmd = [str(exe), "-hide_banner", "-y", "-nostdin", "-loglevel", "error",
           "-progress", "pipe:1", "-nostats", *args]
    log.info("FFmpeg: %s", subprocess.list2cmdline(cmd))
    proc = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        encoding="utf-8", errors="replace", creationflags=_NO_WINDOW,
    )
    # stderr'i ayrı iş parçacığında topla: dolup FFmpeg'i kilitlemesin
    import threading

    err_lines: list[str] = []
    t = threading.Thread(target=lambda: err_lines.extend(proc.stderr), daemon=True)
    t.start()
    last = -1
    for line in proc.stdout:
        key, _, value = line.strip().partition("=")
        if key == "out_time_us" and duration and progress and value.isdigit():
            pct = max(0, min(99, int(int(value) / 1e6 * 100 / duration)))
            if pct != last:
                last = pct
                progress(pct)
    code = proc.wait()
    t.join(5)
    if code != 0:
        detail = "".join(err_lines[-6:]).strip() or f"çıkış kodu {code}"
        raise ConvertError(detail)
    if progress:
        progress(100)


# --- GIF ---------------------------------------------------------------------


def gif_filter(fps: int = GIF_FPS, max_width: int = GIF_MAX_WIDTH) -> str:
    """Tek geçişte palet: renkler videonun kendisinden seçilir, kareler arası titreme az olur.

    Genişlik en fazla `max_width` (küçük videolar büyütülmez), yükseklik orantılı ve çift.
    """
    scale = f"scale='min({max_width},iw)':-2:flags=lanczos"
    return (
        f"fps={fps},{scale},split[a][b];"
        "[a]palettegen=stats_mode=diff:max_colors=256[p];"
        "[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle"
    )


def gif_command(src: Path, dst: Path, fps: int = GIF_FPS, max_width: int = GIF_MAX_WIDTH) -> list[str]:
    return ["-i", str(src), "-filter_complex", gif_filter(fps, max_width), "-loop", "0", str(dst)]


def make_gif(
    src: Path,
    dst: Path | None = None,
    fps: int = GIF_FPS,
    max_width: int = GIF_MAX_WIDTH,
    progress: Callable[[int], None] | None = None,
    ffmpeg: Path | None = None,
) -> Path:
    """Videodan GIF üret; çıktı varsayılan olarak videonun yanında, aynı adla."""
    src = Path(src)
    if not src.is_file():
        raise ConvertError(f"Dosya bulunamadı: {src}")
    exe = ffmpeg or find_ffmpeg()
    dst = Path(dst) if dst else unique_path(src.with_suffix(".gif"))
    info = probe(src, exe)
    run_ffmpeg(gif_command(src, dst, fps, max_width), info.duration, progress, exe)
    log.info("GIF hazır: %s (%d bayt)", dst, dst.stat().st_size)
    return dst
