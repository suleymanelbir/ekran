"""FFmpeg ikilisini bulma.

Arama sırası:
1. EKRAN_FFMPEG ortam değişkeni
2. Uygulamanın yanında gömülü kopya (setup.exe / portable zip: <uygulama>/ffmpeg/ffmpeg.exe)
3. Geliştirme için vendor/ffmpeg/ffmpeg.exe
4. PATH
5. winget kısayol klasörü (%LOCALAPPDATA%\\Microsoft\\WinGet\\Links)
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from ekran.i18n import t

EXE = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"


class FFmpegNotFound(RuntimeError):
    pass


def _app_dir() -> Path:
    from ekran.project import app_dir

    return app_dir()


def candidates() -> list[Path]:
    found: list[Path] = []
    env = os.environ.get("EKRAN_FFMPEG")
    if env:
        found.append(Path(env))
    app = _app_dir()
    found.append(app / "ffmpeg" / EXE)
    found.append(app / "vendor" / "ffmpeg" / EXE)
    on_path = shutil.which("ffmpeg")
    if on_path:
        found.append(Path(on_path))
    # winget ile kurulmuş ama PATH bu süreçte henüz güncellenmemişse
    local = os.environ.get("LOCALAPPDATA")
    if local:
        found.append(Path(local) / "Microsoft" / "WinGet" / "Links" / EXE)
    return found


def find_ffmpeg() -> Path:
    for path in candidates():
        if path.is_file():
            return path
    raise FFmpegNotFound(t(
        "FFmpeg bulunamadı. PATH'e ekleyin ya da EKRAN_FFMPEG ile yolunu belirtin.",
        "FFmpeg not found. Add it to PATH or set its path with EKRAN_FFMPEG.",
    ))


def version(ffmpeg: Path | None = None) -> str:
    exe = ffmpeg or find_ffmpeg()
    out = subprocess.run(
        [str(exe), "-hide_banner", "-version"],
        capture_output=True,
        text=True,
        check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return out.stdout.splitlines()[0] if out.stdout else "?"
