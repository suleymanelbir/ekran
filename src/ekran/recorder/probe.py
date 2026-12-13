"""Bu makinede neyin çalıştığını yoklar: ddagrab, donanım kodlayıcılar, birincil monitör.

Yoklamalar küçük FFmpeg denemeleridir (1-5 kare) ve süreç boyunca önbelleğe alınır.
"""

from __future__ import annotations

import subprocess
import sys
from functools import lru_cache
from pathlib import Path

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Donanım kodlayıcılar, denenme sırasıyla; hiçbiri açılmazsa libx264
HW_ENCODERS = ("h264_nvenc", "h264_qsv", "h264_amf")
SW_ENCODER = "libx264"


def _run(ffmpeg: Path | str, args: list[str], timeout: float = 15) -> tuple[bool, str]:
    try:
        p = subprocess.run(
            [str(ffmpeg), "-hide_banner", "-loglevel", "error", *args],
            check=False,  # dönüş kodunu kendimiz yorumluyoruz
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=_NO_WINDOW,
        )
    except (subprocess.TimeoutExpired, OSError) as e:
        return False, str(e)
    return p.returncode == 0, p.stderr.strip()


@lru_cache(maxsize=8)
def ddagrab_error(ffmpeg: str, output_idx: int = 0) -> str | None:
    """ddagrab bu monitörde çalışıyorsa None, çalışmıyorsa hata satırı."""
    ok, err = _run(
        ffmpeg,
        ["-f", "lavfi", "-i", f"ddagrab=output_idx={output_idx}:framerate=30",
         "-frames:v", "1", "-vf", "hwdownload,format=bgra", "-f", "null", "-"],
    )
    if ok:
        return None
    return err.splitlines()[-1] if err else "bilinmeyen hata"


def pix_fmt_for(encoder: str) -> str:
    return "yuv420p" if encoder == SW_ENCODER else "nv12"


@lru_cache(maxsize=8)
def encoder_works(ffmpeg: str, encoder: str) -> bool:
    ok, _ = _run(
        ffmpeg,
        ["-f", "lavfi", "-i", "color=c=black:s=256x256:r=30", "-frames:v", "5",
         "-pix_fmt", pix_fmt_for(encoder), "-c:v", encoder, "-f", "null", "-"],
    )
    return ok


def pick_encoder(ffmpeg: Path | str) -> str:
    """Ekran kartının kodlayıcısını seç (NVIDIA → Intel → AMD), yoksa libx264."""
    for name in HW_ENCODERS:
        if encoder_works(str(ffmpeg), name):
            return name
    return SW_ENCODER


def primary_monitor_size() -> tuple[int, int] | None:
    """Birincil monitörün fiziksel piksel boyutu (Windows dışında None)."""
    if sys.platform != "win32":
        return None
    import ctypes

    try:
        # DPI ölçeklemesinden etkilenmeyen gerçek piksel değerleri için
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (AttributeError, OSError):
        pass  # zaten ayarlıysa (ör. Qt ayarladıysa) hata verir; sorun değil
    w = ctypes.windll.user32.GetSystemMetrics(0)  # SM_CXSCREEN
    h = ctypes.windll.user32.GetSystemMetrics(1)  # SM_CYSCREEN
    return (w, h) if w > 0 and h > 0 else None
