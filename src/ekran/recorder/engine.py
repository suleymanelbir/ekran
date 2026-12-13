"""FFmpeg tabanlı kayıt motoru.

Yakalama yöntemi (backend):
- ddagrab: Desktop Duplication API; görüntüyü ekran kartından alır, hızlı ve işlemciyi yormaz.
- gdigrab: eski GDI yöntemi; her yerde çalışır ama yavaştır. ddagrab açılmazsa
  (Uzak Masaüstü, eski ekran kartı) buna düşülür ve uyarı verilir. Pencere kaydı da bununla yapılır.

Kodlayıcı: h264_nvenc / h264_qsv / h264_amf içinden çalışan ilki, yoksa libx264 (ultrafast).

Kullanım:
    rec = Recorder(RecordOptions(duration=5))
    print(rec.backend, rec.encoder, rec.warnings)
    rec.start()
    result = rec.wait()          # süre verildiyse kendiliğinden biter
    # ya da süresiz kayıtta: rec.stop()
"""

from __future__ import annotations

import re
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ekran.config import Settings
from ekran.ffmpeg import find_ffmpeg
from ekran.recorder import probe

# Ayrı süreç grubu: Ctrl+C FFmpeg'e doğrudan gitmesin, biz 'q' ile düzgünce kapatalım
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(
    subprocess, "CREATE_NEW_PROCESS_GROUP", 0
)

BACKENDS = ("auto", "ddagrab", "gdigrab")


class RecorderError(RuntimeError):
    pass


@dataclass(frozen=True)
class Region:
    x: int
    y: int
    width: int
    height: int

    @classmethod
    def parse(cls, text: str) -> Region:
        parts = [int(p) for p in text.replace(" ", "").split(",")]
        if len(parts) != 4 or parts[2] <= 0 or parts[3] <= 0:
            raise ValueError("Alan biçimi: x,y,genişlik,yükseklik (ör. 0,0,1280,720)")
        return cls(*parts)

    def inside(self, width: int, height: int) -> bool:
        return (
            self.x >= 0 and self.y >= 0
            and self.x + self.width <= width and self.y + self.height <= height
        )


@dataclass
class RecordOptions:
    output: Path | None = None          # None ise Videolar\ekran\ekran_<tarih>.mp4
    fps: int = 30
    duration: float | None = None       # saniye; None ise stop() çağrılana kadar
    region: Region | None = None        # None ve window None ise birincil monitör
    window: str | None = None           # pencere başlığı (her zaman gdigrab)
    draw_mouse: bool = True
    quality: int = 23                   # CRF/CQ; düşük = daha kaliteli/büyük
    backend: str = "auto"               # auto | ddagrab | gdigrab
    encoder: str = "auto"               # auto | h264_nvenc | h264_qsv | h264_amf | libx264
    x264_preset: str = "ultrafast"      # işlemciyi az yormak için


@dataclass
class RecordResult:
    path: Path
    returncode: int
    elapsed: float
    frames: int | None
    dropped: int | None
    duplicated: int | None
    backend: str
    encoder: str
    log: str


def default_output(settings: Settings | None = None) -> Path:
    folder = (settings or Settings()).output_dir
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    return folder / f"ekran_{stamp}.mp4"


def encoder_args(encoder: str, quality: int, x264_preset: str = "ultrafast") -> list[str]:
    q = str(quality)
    if encoder == "h264_nvenc":
        args = ["-preset", "p4", "-rc", "vbr", "-cq", q, "-b:v", "0"]
    elif encoder == "h264_qsv":
        args = ["-preset", "veryfast", "-global_quality", q]
    elif encoder == "h264_amf":
        args = ["-quality", "speed", "-rc", "cqp", "-qp_i", q, "-qp_p", q]
    else:
        args = ["-preset", x264_preset, "-crf", q]
    return ["-c:v", encoder, *args, "-pix_fmt", probe.pix_fmt_for(encoder)]


def build_command(
    opts: RecordOptions,
    ffmpeg: Path,
    output: Path,
    backend: str = "gdigrab",
    encoder: str = "libx264",
    region: Region | None = None,
) -> list[str]:
    """FFmpeg komutunu kur. `region` çözülmüş yakalama alanıdır (ddagrab'da monitöre göre)."""
    mouse = "1" if opts.draw_mouse else "0"
    # -nostdin YOK: durdurmak için stdin'e 'q' yazıyoruz
    cmd = [str(ffmpeg), "-hide_banner", "-y", "-loglevel", "info"]
    # yuv420p/nv12 çift boyut ister
    filters = ["crop=trunc(iw/2)*2:trunc(ih/2)*2"]

    if backend == "ddagrab":
        src = f"ddagrab=output_idx=0:framerate={opts.fps}:draw_mouse={mouse}"
        if region:
            src += (
                f":offset_x={region.x}:offset_y={region.y}"
                f":video_size={region.width}x{region.height}"
            )
        cmd += ["-f", "lavfi", "-i", src]
        # Kareler ekran kartı belleğinde; kodlayıcıya vermeden önce indir
        filters = ["hwdownload", "format=bgra", *filters]
    else:
        cmd += ["-f", "gdigrab", "-framerate", str(opts.fps), "-draw_mouse", mouse]
        if region and not opts.window:
            cmd += [
                "-offset_x", str(region.x), "-offset_y", str(region.y),
                "-video_size", f"{region.width}x{region.height}",
            ]
        cmd += ["-i", f"title={opts.window}" if opts.window else "desktop"]

    if opts.duration:
        cmd += ["-t", f"{opts.duration:g}"]
    cmd += ["-vf", ",".join(filters)]
    cmd += encoder_args(encoder, opts.quality, opts.x264_preset)
    cmd += ["-fps_mode", "cfr", "-movflags", "+faststart", str(output)]
    return cmd


def _parse_stats(log: str) -> tuple[int | None, int | None, int | None]:
    """Son ilerleme satırından (kare, atlanan, tekrarlanan)."""
    frames = dup = drop = None
    for line in re.split(r"[\r\n]+", log):
        m = re.search(r"frame=\s*(\d+)", line)
        if m:
            frames = int(m.group(1))
            d = re.search(r"dup=\s*(\d+)", line)
            p = re.search(r"drop=\s*(\d+)", line)
            dup = int(d.group(1)) if d else dup
            drop = int(p.group(1)) if p else drop
    return frames, drop, dup


class Recorder:
    def __init__(self, opts: RecordOptions | None = None, ffmpeg: Path | None = None):
        self.opts = opts or RecordOptions()
        if self.opts.backend not in BACKENDS:
            raise RecorderError(f"Bilinmeyen yakalama yöntemi: {self.opts.backend}")
        self.ffmpeg = ffmpeg or find_ffmpeg()
        self.output = self.opts.output or default_output()
        self.warnings: list[str] = []
        self.backend, self.region = self._resolve_capture()
        self.encoder = self._resolve_encoder()
        self._proc: subprocess.Popen[bytes] | None = None
        self._t0 = 0.0

    # --- seçim -----------------------------------------------------------

    def _resolve_capture(self) -> tuple[str, Region | None]:
        o = self.opts
        if o.window:
            return "gdigrab", None
        size = probe.primary_monitor_size()
        monitor = Region(0, 0, *size) if size else None
        # Tam ekran = birincil monitör
        region = o.region or monitor

        if o.backend == "gdigrab":
            return "gdigrab", region
        if o.region and monitor and not o.region.inside(monitor.width, monitor.height):
            msg = "Alan birincil monitörün dışına taşıyor; gdigrab kullanılıyor."
            if o.backend == "ddagrab":
                raise RecorderError(msg)
            self.warnings.append(msg)
            return "gdigrab", region

        err = probe.ddagrab_error(str(self.ffmpeg), 0)
        if err is None:
            # ddagrab monitöre göre çalışır; tam ekranda alan vermeye gerek yok
            return "ddagrab", o.region
        if o.backend == "ddagrab":
            raise RecorderError(f"ddagrab açılamadı: {err}")
        self.warnings.append(
            "ddagrab (Desktop Duplication) açılamadı; gdigrab'a geçildi. Kare hızı düşük olabilir. "
            f"Olası sebep: Uzak Masaüstü ya da Direct3D 11 desteklemeyen ekran kartı. ({err})"
        )
        return "gdigrab", region

    def _resolve_encoder(self) -> str:
        if self.opts.encoder != "auto":
            return self.opts.encoder
        enc = probe.pick_encoder(self.ffmpeg)
        if enc == probe.SW_ENCODER:
            self.warnings.append(
                "Donanım kodlayıcı (NVENC/QSV/AMF) bulunamadı; libx264 kullanılıyor "
                "(işlemci kullanımı daha yüksek)."
            )
        return enc

    # --- çalışma ---------------------------------------------------------

    @property
    def running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def command(self) -> list[str]:
        return build_command(
            self.opts, self.ffmpeg, self.output, self.backend, self.encoder, self.region
        )

    def start(self) -> None:
        if self.running:
            raise RecorderError("Kayıt zaten sürüyor.")
        self.output.parent.mkdir(parents=True, exist_ok=True)
        self._t0 = time.monotonic()
        self._proc = subprocess.Popen(
            self.command(),
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            creationflags=_NO_WINDOW,
        )

    def stop(self, timeout: float = 15) -> RecordResult:
        """Kaydı düzgünce bitir: FFmpeg'e 'q' gönder ki MP4 dosyası kapansın."""
        if self._proc and self._proc.poll() is None and self._proc.stdin:
            try:
                self._proc.stdin.write(b"q")
                self._proc.stdin.flush()
            except OSError:
                pass  # süreç zaten kapanıyor
        return self.wait(timeout)

    def wait(self, timeout: float | None = None) -> RecordResult:
        if not self._proc:
            raise RecorderError("Kayıt başlatılmadı.")
        try:
            _, err = self._proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            self._proc.kill()
            _, err = self._proc.communicate()
        log = err.decode("utf-8", "replace") if err else ""
        frames, drop, dup = _parse_stats(log)
        result = RecordResult(
            path=self.output,
            returncode=self._proc.returncode,
            elapsed=time.monotonic() - self._t0,
            frames=frames,
            dropped=drop,
            duplicated=dup,
            backend=self.backend,
            encoder=self.encoder,
            log=log,
        )
        if result.returncode != 0 or not self.output.is_file():
            tail = "\n".join(log.strip().splitlines()[-8:])
            raise RecorderError(f"FFmpeg hata verdi (kod {result.returncode}):\n{tail}")
        return result
