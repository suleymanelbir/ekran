"""Kamera (web kamerası): aygıt listesi ve kareleri okuyan FFmpeg komutu.

Kamera görüntüsü kaydın içine FFmpeg'le karıştırılmaz: ekranda, kaydedilen alanın köşesinde yuvarlak
bir pencerede gösterilir ve ekran kaydı onu olduğu gibi yakalar (Loom'daki gibi). Böylece taşınabilir,
kayıt sırasında açılıp kapatılabilir ve kayıt motoruna dokunmaz. Kareler pakette zaten olan FFmpeg ile
(DirectShow) okunur; Qt Multimedia gerekmez.
"""

from __future__ import annotations

import re
import subprocess
from functools import lru_cache

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_DSHOW_VIDEO = re.compile(r'"(?P<name>[^"]+)"\s+\(video\)')

OFF = ""          # ayar: kamera kapalı
AUTO = "auto"     # ayar: ilk bulunan kamera
FRAME = 320       # okunan kare (kare biçiminde, piksel)
FPS = 24
SIZES = {"small": 160, "medium": 220, "large": 300}  # balonun çapı (mantıksal piksel)


def parse_video_devices(output: str) -> list[str]:
    """`ffmpeg -list_devices true -f dshow -i dummy` çıktısından kamera adları."""
    return [m.group("name") for m in _DSHOW_VIDEO.finditer(output)]


@lru_cache(maxsize=4)
def video_devices(ffmpeg: str) -> tuple[str, ...]:
    try:
        p = subprocess.run(
            [ffmpeg, "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"],
            check=False, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=15, creationflags=_NO_WINDOW,
        )
    except (subprocess.TimeoutExpired, OSError):
        return ()
    return tuple(parse_video_devices(p.stderr))


def resolve_device(setting: str, devices: tuple[str, ...] | list[str]) -> str | None:
    """Ayardaki kamera: kapalıysa ya da takılı değilse None."""
    if setting == OFF or not devices:
        return None
    if setting == AUTO:
        return devices[0]
    return setting if setting in devices else None


def dshow_input(device: str) -> list[str]:
    return ["-f", "dshow", "-rtbufsize", "64M", "-i", f"video={device}"]


def feed_command(ffmpeg: str, input_args: list[str], size: int = FRAME, fps: int = FPS) -> list[str]:
    """Kamerayı ortasından kare kırpıp `size`x`size` RGB ham kareler olarak stdout'a yazar."""
    vf = f"crop='min(iw,ih)':'min(iw,ih)',scale={size}:{size},fps={fps}"
    return [ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", *input_args,
            "-an", "-vf", vf, "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
