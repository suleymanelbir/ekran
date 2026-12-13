"""FFmpeg tabanlı kayıt motoru.

Yakalama yöntemi (backend):
- ddagrab: Desktop Duplication API; görüntüyü ekran kartından alır, hızlı ve işlemciyi yormaz.
  Monitörün bağlı olduğu ekran kartına yönlendirilir (çok kartlı makinelerde önemli).
- gdigrab: eski GDI yöntemi; her yerde çalışır ama yavaştır. ddagrab açılmazsa
  (Uzak Masaüstü, eski ekran kartı) buna düşülür, uyarı verilir ve akıcı kalsın diye
  kare hızı düşürülür. Pencere kaydı da bununla yapılır.

Kodlayıcı: h264_nvenc / h264_qsv / h264_amf içinden çalışan ilki, yoksa libx264 (ultrafast).

Kullanım:
    rec = Recorder(RecordOptions(duration=5))
    print(rec.plan, rec.warnings)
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
from ekran.recorder.probe import Monitor

# Ayrı süreç grubu: Ctrl+C FFmpeg'e doğrudan gitmesin, biz 'q' ile düzgünce kapatalım
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(
    subprocess, "CREATE_NEW_PROCESS_GROUP", 0
)

BACKENDS = ("auto", "ddagrab", "gdigrab")
DDAGRAB_FPS = 30
# gdigrab eski makinelerde ~15 kare/sn'de tıkanıyor. Bu hızda yakalamak, 30 isteyip
# düzensiz kopya kareler almaktan daha akıcı görünür.
GDIGRAB_FPS = 15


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


@dataclass
class RecordOptions:
    output: Path | None = None          # None ise Videolar\ekran\ekran_<tarih>.mp4
    fps: int | None = None              # None: ddagrab 30, gdigrab 15
    duration: float | None = None       # saniye; None ise stop() çağrılana kadar
    monitor: int | None = None          # monitör sırası (0 = birincil); None ise birincil
    region: Region | None = None        # sanal masaüstü koordinatı; monitör yerine
    window: str | None = None           # pencere başlığı (her zaman gdigrab)
    draw_mouse: bool = True
    quality: int = 23                   # CRF/CQ; düşük = daha kaliteli/büyük
    backend: str = "auto"               # auto | ddagrab | gdigrab
    encoder: str = "auto"               # auto | h264_nvenc | h264_qsv | h264_amf | libx264
    x264_preset: str = "ultrafast"      # işlemciyi az yormak için


@dataclass(frozen=True)
class CapturePlan:
    """Çözülmüş yakalama ayarları: FFmpeg komutu bundan kurulur."""

    backend: str                 # ddagrab | gdigrab
    encoder: str
    fps: int
    # gdigrab: sanal masaüstü koordinatı. ddagrab: monitörün sol üst köşesine göre;
    # None ise monitörün tamamı.
    region: Region | None = None
    adapter: int = 0             # ddagrab: ekran kartı (d3d11va aygıt numarası)
    output: int = 0              # ddagrab: kartın çıkışı (output_idx)
    window: str | None = None    # gdigrab: pencere başlığı


@dataclass
class RecordResult:
    path: Path
    returncode: int
    elapsed: float
    frames: int | None
    dropped: int | None
    duplicated: int | None
    plan: CapturePlan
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
    opts: RecordOptions, plan: CapturePlan, ffmpeg: Path, output: Path
) -> list[str]:
    mouse = "1" if opts.draw_mouse else "0"
    # -nostdin YOK: durdurmak için stdin'e 'q' yazıyoruz
    cmd = [str(ffmpeg), "-hide_banner", "-y", "-loglevel", "info"]
    even = "crop=trunc(iw/2)*2:trunc(ih/2)*2"  # yuv420p/nv12 çift boyut ister
    r = plan.region

    if plan.backend == "ddagrab":
        src = f"ddagrab=output_idx={plan.output}:framerate={plan.fps}:draw_mouse={mouse}"
        if r:
            src += f":offset_x={r.x}:offset_y={r.y}:video_size={r.width}x{r.height}"
        # Kareler ekran kartı belleğinde; kodlayıcıya vermeden önce indir
        cmd += probe.ddagrab_input_args(plan.adapter, src, ["hwdownload", "format=bgra", even])
    else:
        cmd += ["-f", "gdigrab", "-framerate", str(plan.fps), "-draw_mouse", mouse]
        if r and not plan.window:
            cmd += [
                "-offset_x", str(r.x), "-offset_y", str(r.y),
                "-video_size", f"{r.width}x{r.height}",
            ]
        cmd += ["-i", f"title={plan.window}" if plan.window else "desktop", "-vf", even]

    if opts.duration:
        cmd += ["-t", f"{opts.duration:g}"]
    cmd += encoder_args(plan.encoder, opts.quality, opts.x264_preset)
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


def _fallback_monitors() -> list[Monitor]:
    """DXGI okunamazsa: yalnız birincil monitör, ilk kartın ilk çıkışı varsayılır."""
    size = probe.primary_monitor_size()
    if not size:
        return []
    return [Monitor(0, 0, 0, "?", "", 0, 0, size[0], size[1], primary=True)]


class Recorder:
    def __init__(self, opts: RecordOptions | None = None, ffmpeg: Path | None = None):
        self.opts = opts or RecordOptions()
        if self.opts.backend not in BACKENDS:
            raise RecorderError(f"Bilinmeyen yakalama yöntemi: {self.opts.backend}")
        self.ffmpeg = ffmpeg or find_ffmpeg()
        self.output = self.opts.output or default_output()
        self.warnings: list[str] = []
        self.monitor: Monitor | None = None
        self.plan = self._plan()
        self._proc: subprocess.Popen[bytes] | None = None
        self._t0 = 0.0

    # --- seçim -----------------------------------------------------------

    def _pick_monitor(self, monitors: list[Monitor]) -> Monitor | None:
        o = self.opts
        if o.monitor is not None:
            if not 0 <= o.monitor < len(monitors):
                raise RecorderError(
                    f"Monitör {o.monitor} yok; {len(monitors)} monitör bulundu (0-{len(monitors) - 1})."
                )
            return monitors[o.monitor]
        if o.region:
            r = o.region
            return next((m for m in monitors if m.contains(r.x, r.y, r.width, r.height)), None)
        return monitors[0] if monitors else None

    def _gdigrab(self, region: Region | None, window: str | None = None) -> CapturePlan:
        return CapturePlan(
            backend="gdigrab",
            encoder=self._encoder(),
            fps=self.opts.fps or GDIGRAB_FPS,
            region=region,
            window=window,
        )

    def _plan(self) -> CapturePlan:
        o = self.opts
        if o.window:
            return self._gdigrab(None, o.window)

        monitors = probe.list_monitors() or _fallback_monitors()
        mon = self.monitor = self._pick_monitor(monitors)

        if mon is None:
            if o.region is None:
                raise RecorderError("Monitör bulunamadı.")
            msg = "Alan tek bir monitörün içinde değil; gdigrab kullanılıyor."
            if o.backend == "ddagrab":
                raise RecorderError(msg)
            self.warnings.append(msg)
            return self._gdigrab(o.region)

        # Sanal masaüstü koordinatı (gdigrab) ve monitöre göre koordinat (ddagrab)
        desktop = o.region or Region(mon.x, mon.y, mon.width, mon.height)
        if o.backend == "gdigrab":
            return self._gdigrab(desktop)

        err = probe.ddagrab_error(str(self.ffmpeg), mon.adapter, mon.output)
        if err is None:
            local = (
                Region(o.region.x - mon.x, o.region.y - mon.y, o.region.width, o.region.height)
                if o.region else None
            )
            return CapturePlan(
                backend="ddagrab",
                encoder=self._encoder(),
                fps=o.fps or DDAGRAB_FPS,
                region=local,
                adapter=mon.adapter,
                output=mon.output,
            )
        if o.backend == "ddagrab":
            raise RecorderError(f"ddagrab açılamadı ({mon.adapter_name}): {err}")
        plan = self._gdigrab(desktop)
        self.warnings.append(
            f"ddagrab bu monitörün ekran kartında açılamadı ({mon.adapter_name}: {err}). "
            f"gdigrab'a geçildi; akıcı kalsın diye {plan.fps} kare/sn kaydediliyor. "
            "Olası sebep: Uzak Masaüstü ya da Direct3D 11 desteklemeyen ekran kartı."
        )
        return plan

    def _encoder(self) -> str:
        if self.opts.encoder != "auto":
            return self.opts.encoder
        enc = probe.pick_encoder(self.ffmpeg)
        if enc == probe.SW_ENCODER:
            msg = (
                "Donanım kodlayıcı (NVENC/QSV/AMF) bulunamadı; libx264 kullanılıyor "
                "(işlemci kullanımı daha yüksek)."
            )
            if msg not in self.warnings:
                self.warnings.append(msg)
        return enc

    # --- çalışma ---------------------------------------------------------

    @property
    def running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def command(self) -> list[str]:
        return build_command(self.opts, self.plan, self.ffmpeg, self.output)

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
            plan=self.plan,
            log=log,
        )
        if result.returncode != 0 or not self.output.is_file():
            tail = "\n".join(log.strip().splitlines()[-8:])
            raise RecorderError(f"FFmpeg hata verdi (kod {result.returncode}):\n{tail}")
        return result
