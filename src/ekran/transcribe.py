"""Konuşmayı yazıya dökme: FFmpeg'in whisper filtresi (whisper.cpp), tamamen bu bilgisayarda.

Ses hiçbir yere gönderilmez. Gereken tek şey bir whisper.cpp model dosyasıdır; kurulumu büyütmemek
için pakete girmez, kullanıcı Ayarlar'dan isterse bir kez indirilir (`config_dir()/modeller`).
"""

from __future__ import annotations

import logging
import os
import re
import subprocess
import tempfile
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from ekran.config import config_dir
from ekran.convert import ConvertError
from ekran.ffmpeg import find_ffmpeg
from ekran.i18n import t

log = logging.getLogger(__name__)

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
BASE_URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/"


@dataclass(frozen=True)
class Model:
    key: str
    file: str
    size: int  # bayt (indirme doğrulaması ve arayüzdeki boyut)
    label_tr: str
    label_en: str

    @property
    def label(self) -> str:
        return t(self.label_tr, self.label_en)

    @property
    def megabytes(self) -> int:
        return round(self.size / 1_000_000)


MODELS = {
    "base": Model("base", "ggml-base.bin", 147_951_465, "Hızlı (temel)", "Fast (base)"),
    "small": Model("small", "ggml-small.bin", 487_601_967, "Daha doğru (küçük)", "More accurate (small)"),
}
DEFAULT_MODEL = "base"
LANGUAGES = ("auto", "tr", "en")


class TranscribeError(ConvertError):
    pass


@dataclass(frozen=True)
class Segment:
    start: float
    end: float
    text: str


def model_dir() -> Path:
    return config_dir() / "modeller"


def model_path(key: str) -> Path:
    return model_dir() / MODELS[key].file


def model_ready(key: str) -> bool:
    p = model_path(key)
    return p.is_file() and p.stat().st_size == MODELS[key].size


def download_model(
    key: str,
    progress: Callable[[int], None] | None = None,
    cancelled: Callable[[], bool] | None = None,
    url: str | None = None,
) -> Path:
    """Modeli indir (.part dosyasına, boyut doğrulanınca yerine taşı)."""
    model = MODELS[key]
    dest = model_path(key)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(".part")
    req = urllib.request.Request(url or BASE_URL + model.file, headers={"User-Agent": "ekran"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r, part.open("wb") as f:
            done = 0
            while chunk := r.read(1 << 20):
                if cancelled and cancelled():
                    raise TranscribeError(t("İndirme durduruldu.", "Download stopped."))
                f.write(chunk)
                done += len(chunk)
                if progress:
                    progress(min(99, done * 100 // model.size))
        if part.stat().st_size != model.size:
            raise TranscribeError(t("İndirilen model eksik ya da bozuk; yeniden dene.",
                                    "The downloaded model is incomplete; try again."))
        os.replace(part, dest)
    except OSError as e:
        raise TranscribeError(t(f"Model indirilemedi: {e}", f"Couldn't download the model: {e}")) from e
    finally:
        part.unlink(missing_ok=True)
    if progress:
        progress(100)
    log.info("Whisper modeli indirildi: %s", dest)
    return dest


# --- yazıya dökme ---------------------------------------------------------------------


def _filter_value(path: Path) -> str:
    """Süzgeç seçeneği olarak yol. İki kaçış düzeyi: önce seçenek değeri, sonra süzgeç zinciri."""
    text = str(path).replace("\\", "/")
    value = "".join("\\" + c if c in "\\':" else c for c in text)          # seçenek düzeyi
    return "".join("\\" + c if c in "\\'[],;" else c for c in value)     # süzgeç zinciri düzeyi


def transcribe_command(exe: str, video: Path, model: Path, srt: Path, language: str = "auto") -> list[str]:
    opts = [
        f"model={_filter_value(model)}",
        f"language={language}",
        "use_gpu=false",  # bazı ekran kartı sürücülerinde çöküyor; işlemci yeterince hızlı
        "queue=10",
        "format=srt",
        f"destination={_filter_value(srt)}",
    ]
    return [exe, "-hide_banner", "-nostdin", "-nostats", "-progress", "pipe:1", "-i", str(video),
            "-vn", "-af", "aresample=16000,whisper=" + ":".join(opts), "-f", "null", "-"]


def has_audio(video: Path, ffmpeg: Path | None = None) -> bool:
    exe = ffmpeg or find_ffmpeg()
    out = subprocess.run([str(exe), "-hide_banner", "-i", str(video)], check=False, capture_output=True,
                         text=True, encoding="utf-8", errors="replace", creationflags=_NO_WINDOW,
                         timeout=30).stderr
    return re.search(r"Stream #\S+.*: Audio:", out) is not None


def transcribe(
    video: Path,
    model: str = DEFAULT_MODEL,
    language: str = "auto",
    ffmpeg: Path | None = None,
    duration: float | None = None,
    progress: Callable[[int], None] | None = None,
) -> list[Segment]:
    """Videodaki konuşmanın parçaları. Ses yoksa boş liste."""
    if not model_ready(model):
        raise TranscribeError(t("Konuşma modeli indirilmemiş. Ayarlar → Rehber bölümünden indir.",
                                "The speech model isn't downloaded. Download it in Settings → Guide."))
    exe = ffmpeg or find_ffmpeg()
    if not has_audio(video, exe):
        return []
    with tempfile.TemporaryDirectory(prefix="ekran-whisper-") as tmp:
        srt = Path(tmp) / "konusma.srt"
        cmd = transcribe_command(str(exe), video, model_path(model), srt,
                                 language if language in LANGUAGES else "auto")
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                encoding="utf-8", errors="replace", creationflags=_NO_WINDOW)
        assert proc.stdout is not None
        for line in proc.stdout:
            if progress and duration and line.startswith("out_time_us="):
                try:
                    progress(min(99, int(int(line.split("=", 1)[1]) / 1e4 / duration)))
                except ValueError:
                    pass
        err = proc.stderr.read() if proc.stderr else ""
        if proc.wait() != 0:
            raise TranscribeError(err.strip()[-300:] or t("Yazıya dökülemedi.", "Transcription failed."))
        segments = parse_srt(srt.read_text(encoding="utf-8", errors="replace")) if srt.exists() else []
    if progress:
        progress(100)
    return segments


_TIME = r"(\d+):(\d+):(\d+)[,.](\d+)"


def _seconds(h: str, m: str, s: str, ms: str) -> float:
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 10 ** len(ms)


def parse_srt(text: str) -> list[Segment]:
    out = []
    for block in re.split(r"\r?\n\s*\r?\n", text.strip()):
        lines = [x.strip() for x in block.splitlines() if x.strip()]
        for i, line in enumerate(lines):
            if m := re.match(_TIME + r"\s*-->\s*" + _TIME, line):
                g = m.groups()
                words = " ".join(lines[i + 1:]).strip()
                if words and not re.fullmatch(r"[\[(].*[\])]", words):  # [Müzik], (sessizlik)
                    out.append(Segment(_seconds(*g[:4]), _seconds(*g[4:]), words))
                break
    return out


def format_srt(segments: Sequence[Segment]) -> str:
    def stamp(x: float) -> str:
        ms = round(x * 1000)
        h, ms = divmod(ms, 3_600_000)
        m, ms = divmod(ms, 60_000)
        s, ms = divmod(ms, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    return "".join(f"{i}\n{stamp(s.start)} --> {stamp(s.end)}\n{s.text}\n\n" for i, s in enumerate(segments, 1))


def assign_to_steps(segments: Sequence[Segment], times: Sequence[float]) -> list[str]:
    """Her adıma, o adımdan bir sonrakine kadar söylenenler. Başlamadan söylenenler ilk adıma."""
    notes: list[list[str]] = [[] for _ in times]
    if not times:
        return []
    for seg in segments:
        # Cümlenin ortası; whisper sessizlikten sonraki cümlenin başını sessizliğin içine çekebildiği
        # için bitişin bir saniye öncesi daha geçse o alınır.
        at = max((seg.start + seg.end) / 2, seg.end - 1.0)
        idx = 0
        for i, st in enumerate(times):
            if st - 0.5 <= at:  # tıklamadan hemen önce başlayan cümle o adımın
                idx = i
        notes[idx].append(seg.text)
    return [" ".join(n) for n in notes]
