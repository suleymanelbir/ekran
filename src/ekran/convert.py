"""Kayıt sonrası dönüştürmeler (FFmpeg ile): GIF, bulanıklaştırma.

Hepsi `run_ffmpeg` üzerinden çalışır: `-progress pipe:1` çıktısından yüzde hesaplanır,
hata olursa FFmpeg'in son satırları ConvertError'a konur.
"""

from __future__ import annotations

import logging
import os
import re
import subprocess
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from ekran.ffmpeg import find_ffmpeg
from ekran.i18n import t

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
    reader = threading.Thread(target=lambda: err_lines.extend(proc.stderr), daemon=True)
    reader.start()
    last = -1
    for line in proc.stdout:
        key, _, value = line.strip().partition("=")
        if key == "out_time_us" and duration and progress and value.isdigit():
            pct = max(0, min(99, int(int(value) / 1e6 * 100 / duration)))
            if pct != last:
                last = pct
                progress(pct)
    code = proc.wait()
    reader.join(5)
    if code != 0:
        detail = "".join(err_lines[-6:]).strip() or t(f"çıkış kodu {code}", f"exit code {code}")
        raise ConvertError(detail)
    if progress:
        progress(100)


# --- GIF ---------------------------------------------------------------------


GIF_WARN_FRAMES = 300  # bundan uzun GIF'ler çok büyük olur: önce uyar


def gif_frames(duration: float | None, fps: int) -> int:
    """GIF'teki kare sayısı (uyarı için)."""
    return round((duration or 0) * fps)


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
        raise ConvertError(t(f"Dosya bulunamadı: {src}", f"File not found: {src}"))
    exe = ffmpeg or find_ffmpeg()
    dst = Path(dst) if dst else unique_path(src.with_suffix(".gif"))
    info = probe(src, exe)
    run_ffmpeg(gif_command(src, dst, fps, max_width), info.duration, progress, exe)
    log.info("GIF hazır: %s (%d bayt)", dst, dst.stat().st_size)
    return dst


# --- Bulanıklaştırma -----------------------------------------------------------

BLUR_MODES = ("blur", "pixel", "black")
MIN_BOX = 8  # piksel


@dataclass(frozen=True)
class Box:
    """Video pikseli cinsinden dikdörtgen; isteğe bağlı olarak yalnız [start, end] saniyelerinde."""

    x: int
    y: int
    width: int
    height: int
    start: float | None = None   # None: videonun başından
    end: float | None = None     # None: videonun sonuna kadar

    @property
    def timed(self) -> bool:
        return self.start is not None or self.end is not None

    def active_at(self, seconds: float) -> bool:
        return ((self.start is None or seconds >= self.start)
                and (self.end is None or seconds <= self.end))

    def clamp(self, vw: int, vh: int) -> Box | None:
        """Videonun içine sığdır, kenarları çift yap (yuv420p); çok küçükse None."""
        left, top = max(0, self.x), max(0, self.y)
        right, bottom = min(vw, self.x + self.width), min(vh, self.y + self.height)
        x, y = left - left % 2, top - top % 2
        w, h = right - x, bottom - y
        w, h = w - w % 2, h - h % 2
        if w < MIN_BOX or h < MIN_BOX:
            return None
        return Box(x, y, w, h, self.start, self.end)


def _enable(box: Box) -> str:
    """Zamanlı kutu için FFmpeg zaman çizelgesi seçeneği."""
    if not box.timed:
        return ""
    start = box.start or 0.0
    end = box.end if box.end is not None else 1e9
    return f":enable='between(t,{start:.3f},{end:.3f})'"


def _piece(box: Box, mode: str) -> str:
    if mode == "blur":
        # Yarıçap kutunun boyutuyla sınırlı olmalı (boxblur şartı); 3 geçiş ≈ Gauss
        return (f"crop={box.width}:{box.height}:{box.x}:{box.y},"
                "boxblur=luma_radius='min(24,min(w,h)/2-1)':luma_power=3"
                ":chroma_radius='min(12,min(cw,ch)/2-1)':chroma_power=3")
    # pixel: en az 4 blok kalsın, blok ~16 px
    bw = max(1, min(box.width // 16, box.width // 4))
    bh = max(1, min(box.height // 16, box.height // 4))
    return (f"crop={box.width}:{box.height}:{box.x}:{box.y},"
            f"scale={bw}:{bh}:flags=area,scale={box.width}:{box.height}:flags=neighbor")


def blur_filter(boxes: Sequence[Box], mode: str = "blur") -> str:
    """Kutuları gizleyen filter_complex; çıkış etiketi [v]."""
    if mode not in BLUR_MODES:
        raise ValueError(t(f"Bilinmeyen etki: {mode}", f"Unknown effect: {mode}"))
    if not boxes:
        raise ValueError(t("En az bir kutu gerekli.", "At least one box is required."))
    if mode == "black":
        draws = ",".join(
            f"drawbox=x={b.x}:y={b.y}:w={b.width}:h={b.height}:color=black:t=fill{_enable(b)}" for b in boxes
        )
        return f"[0:v]{draws}[v]"
    n = len(boxes)
    parts = [f"[0:v]split={n + 1}[base]" + "".join(f"[c{i}]" for i in range(n))]
    for i, b in enumerate(boxes):
        parts.append(f"[c{i}]{_piece(b, mode)}[g{i}]")
    prev = "base"
    for i, b in enumerate(boxes):
        out = "v" if i == n - 1 else f"o{i}"
        parts.append(f"[{prev}][g{i}]overlay={b.x}:{b.y}{_enable(b)}[{out}]")
        prev = out
    return ";".join(parts)


def blur_command(src: Path, dst: Path, boxes: Sequence[Box], mode: str, crf: int = 20) -> list[str]:
    return [
        "-i", str(src), "-filter_complex", blur_filter(boxes, mode),
        "-map", "[v]", "-map", "0:a?",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p",
        "-c:a", "copy", "-movflags", "+faststart", str(dst),
    ]


def blur_video(
    src: Path,
    boxes: Sequence[Box],
    mode: str = "blur",
    dst: Path | None = None,
    crf: int = 20,
    progress: Callable[[int], None] | None = None,
    ffmpeg: Path | None = None,
) -> Path:
    """Kutuları gizleyip yeni video yaz (varsayılan: <ad>_gizli.mp4). Orijinale dokunmaz."""
    src = Path(src)
    if not src.is_file():
        raise ConvertError(t(f"Dosya bulunamadı: {src}", f"File not found: {src}"))
    exe = ffmpeg or find_ffmpeg()
    info = probe(src, exe)
    if not info.width or not info.height:
        raise ConvertError(t("Videonun boyutu okunamadı.", "Could not read the video size."))
    clean = [c for b in boxes if (c := b.clamp(info.width, info.height))]
    if not clean:
        raise ConvertError(t("Gizlenecek alan yok (kutular çok küçük ya da videonun dışında).",
                               "Nothing to hide (the boxes are too small or outside the video)."))
    dst = Path(dst) if dst else unique_path(src.with_name(f"{src.stem}_gizli{src.suffix}"))
    run_ffmpeg(blur_command(src, dst, clean, mode, crf), info.duration, progress, exe)
    log.info("Gizlenmiş video: %s (%d kutu, %s)", dst, len(clean), mode)
    return dst


# --- birleştirme (duraklat / sürdür parçaları) ------------------------------


def concat_list(parts: Sequence[Path], outpoints: Sequence[float | None] | None = None) -> str:
    """FFmpeg concat dosya listesi; tek tırnaklar kaçırılır.

    `outpoints[i]` verilirse i. parça o saniyede biter (sonrası atılır, sonraki parça oradan başlar).
    """
    lines = []
    for i, p in enumerate(parts):
        escaped = str(Path(p).resolve()).replace("'", "'\\''")
        lines.append(f"file '{escaped}'")
        out = outpoints[i] if outpoints and i < len(outpoints) else None
        if out is not None and out > 0:
            lines.append(f"outpoint {out:.3f}")
    return "\n".join(lines) + "\n"


def concat_videos(parts: Sequence[Path], dst: Path, ffmpeg: Path | None = None,
                  outpoints: Sequence[float | None] | None = None) -> Path:
    """Aynı ayarlarla kaydedilmiş parçaları yeniden kodlamadan tek dosyada birleştir.

    `outpoints`: her parçanın bitiş saniyesi (None: sonuna kadar); bkz. concat_list."""
    parts = [Path(p) for p in parts]
    if not parts:
        raise ConvertError(t("Birleştirilecek parça yok.", "No parts to join."))
    missing = [p for p in parts if not p.is_file()]
    if missing:
        raise ConvertError(t(f"Parça bulunamadı: {missing[0]}", f"Part not found: {missing[0]}"))
    exe = ffmpeg or find_ffmpeg()
    fd, name = tempfile.mkstemp(prefix="ekran-parcalar-", suffix=".txt")
    os.close(fd)  # Windows'ta açık tanıtıcı FFmpeg'in okumasını engellemesin
    lst = Path(name)
    try:
        lst.write_text(concat_list(parts, outpoints), encoding="utf-8")
        run_ffmpeg(["-f", "concat", "-safe", "0", "-i", str(lst), "-map", "0", "-c", "copy",
                    "-movflags", "+faststart", str(dst)], None, None, exe)
    finally:
        lst.unlink(missing_ok=True)
    log.info("%d parça birleştirildi: %s", len(parts), dst)
    return Path(dst)


# --- kırpma ------------------------------------------------------------------

MIN_TRIM = 0.5  # saniye: bundan kısa parça üretilmez


def trim_command(src: Path, dst: Path, start: float, end: float, crf: int = 20) -> list[str]:
    """[start, end] aralığını yeniden kodlayarak yaz: kesim kare doğruluğunda olur."""
    return [
        "-ss", f"{start:.3f}", "-to", f"{end:.3f}", "-i", str(src),
        "-map", "0:v:0", "-map", "0:a?",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(dst),
    ]


def check_trim(start: float, end: float, duration: float | None) -> tuple[float, float]:
    """Aralığı doğrula ve videonun içine sığdır; hatalıysa ConvertError."""
    start = max(0.0, start)
    if duration:
        end = min(end, duration)
    if end - start < MIN_TRIM - 1e-6:
        raise ConvertError(t(f"Kalan parça en az {MIN_TRIM:g} saniye olmalı.",
                               f"The remaining part must be at least {MIN_TRIM:g} seconds long."))
    if duration and start <= 0.05 and end >= duration - 0.05:
        raise ConvertError(t("Başlangıç ya da bitişi değiştir; şu an videonun tamamı seçili.",
                               "Change the start or end; the whole video is selected."))
    return start, end


def trim_video(
    src: Path,
    start: float,
    end: float,
    dst: Path | None = None,
    crf: int = 20,
    progress: Callable[[int], None] | None = None,
    ffmpeg: Path | None = None,
) -> Path:
    """Videonun [start, end] saniyelerini yeni dosyaya yaz (varsayılan: <ad>_kirpik.mp4)."""
    src = Path(src)
    if not src.is_file():
        raise ConvertError(t(f"Dosya bulunamadı: {src}", f"File not found: {src}"))
    exe = ffmpeg or find_ffmpeg()
    info = probe(src, exe)
    start, end = check_trim(start, end, info.duration)
    dst = Path(dst) if dst else unique_path(src.with_name(f"{src.stem}_kirpik{src.suffix}"))
    run_ffmpeg(trim_command(src, dst, start, end, crf), end - start, progress, exe)
    log.info("Kırpılmış video: %s (%.2f–%.2f sn)", dst, start, end)
    return dst


def extract_frame(src: Path, seconds: float, ffmpeg: Path | None = None) -> bytes:
    """Videonun `seconds` anındaki karesi (PNG baytları)."""
    exe = ffmpeg or find_ffmpeg()
    out = subprocess.run(
        [str(exe), "-hide_banner", "-loglevel", "error", "-ss", f"{max(0.0, seconds):.3f}",
         "-i", str(src), "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"],
        check=False, capture_output=True, creationflags=_NO_WINDOW, timeout=30,
    )
    if out.returncode != 0 or not out.stdout:
        raise ConvertError(out.stderr.decode("utf-8", "replace").strip()[-300:] or t("Kare alınamadı.", "Could not get the frame."))
    return out.stdout


def move_to_recycle_bin(path: Path) -> None:
    """Dosyayı Geri Dönüşüm Kutusu'na taşı (geri alınabilir). Windows dışında hata verir."""
    import sys

    if sys.platform != "win32":
        raise OSError(t("Geri Dönüşüm Kutusu yalnız Windows'ta destekleniyor.",
                        "The Recycle Bin is only supported on Windows."))
    import ctypes
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [
            ("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT),
            ("pFrom", wintypes.LPCWSTR), ("pTo", wintypes.LPCWSTR),
            ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
            ("hNameMappings", wintypes.LPVOID), ("lpszProgressTitle", wintypes.LPCWSTR),
        ]

    FO_DELETE, FOF_ALLOWUNDO, FOF_NOCONFIRMATION, FOF_SILENT, FOF_NOERRORUI = 3, 0x40, 0x10, 0x4, 0x400
    op = SHFILEOPSTRUCTW(
        None, FO_DELETE, str(Path(path).resolve()) + "\0", None,
        FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI, False, None, None,
    )
    code = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    if code != 0 or op.fAnyOperationsAborted:
        raise OSError(t(f"Geri Dönüşüm Kutusu'na taşınamadı (kod {code}).",
                        f"Could not move to the Recycle Bin (code {code})."))
