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

import dataclasses
import logging
import re
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from ekran.config import Settings
from ekran.ffmpeg import find_ffmpeg
from ekran.i18n import t
from ekran.recorder import audio as audio_mod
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


_log = logging.getLogger(__name__)

# Sabit video zaman ölçeği: duraklat/sürdür parçaları yeniden kodlamadan birleştirilebilsin
# (MP4 yazıcısı aksi halde her kayıtta farklı seçebiliyor: 1/15000, 1/15360…)
MP4_ARGS = ["-video_track_timescale", "90000", "-movflags", "+faststart"]

# Mikrofon seviyesi: her ses karesinin RMS'i (dBFS) FFmpeg günlüğüne yazılır, motor okur
MIC_METER = (
    "astats=metadata=1:reset=1:measure_perchannel=none:measure_overall=RMS_level,"
    "ametadata=mode=print:key=lavfi.astats.Overall.RMS_level"
)
_LEVEL_RE = re.compile(rb"RMS_level=(-?inf|-?[\d.]+)")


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
            raise ValueError(t("Alan biçimi: x,y,genişlik,yükseklik (ör. 0,0,1280,720)",
                               "Area format: x,y,width,height (e.g. 0,0,1280,720)"))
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
    audio: str = "system"               # none | mic | system | both
    mic_device: str | None = None       # None: Windows'un varsayılan mikrofonu
    mic_muted: bool = False             # mikrofon sessiz başlasın (duraklat/sürdür sonrası)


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
    # ses
    system_audio: bool = False   # WASAPI loopback (adlandırılmış kanal üzerinden)
    mic: str | None = None       # dshow mikrofon adı
    audio_rate: int = 48000      # loopback örnekleme hızı
    audio_channels: int = 2      # loopback kanal sayısı
    pipe_path: str | None = None # loopback'in FFmpeg'e aktığı kanal

    @property
    def has_audio(self) -> bool:
        return self.system_audio or self.mic is not None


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
    # Sesli kayıtta durdurma isteğinin video zamanındaki yeri (sn). FFmpeg 'q'yu işleyene kadar
    # yakalama sürer; parçalar birleştirilirken bu noktadan kesilir ki duraklatılan an videoya girmesin.
    cut_at: float | None = None


def default_output(settings: Settings | None = None) -> Path:
    from ekran import naming

    s = settings or Settings()
    return naming.unique(s.output_dir / f"{naming.stem_for(s.name_template)}.mp4")


FALLBACK_LEVELS = 2
AUDIO_START_WAIT_S = 6.0  # durdurmadan önce sistem sesinin ilk verisini en çok bu kadar bekle


def mp4_complete(path: Path) -> bool:
    """MP4'ün üst düzey kutularında `moov` var mı? (Yoksa dosya oynatılamaz.)

    FFmpeg `moov`'u en sonda yazar; kayıt hatayla yarıda kesilirse ftyp + mdat kalır.
    Böyle dosya Gezgin'in küçük resim/özellik okuyucusunu kilitleyebilir. Yalnız kutu
    başlıkları okunur, GB'lık dosyada bile anında biter.
    """
    try:
        size = path.stat().st_size
        with path.open("rb") as f:
            pos = 0
            while pos + 8 <= size:
                f.seek(pos)
                head = f.read(16)
                if len(head) < 8:
                    return False
                box = int.from_bytes(head[:4], "big")
                kind = head[4:8]
                if kind == b"moov":
                    return True
                if box == 1:  # 64 bit boyut
                    if len(head) < 16:
                        return False
                    box = int.from_bytes(head[8:16], "big")
                elif box == 0:  # dosya sonuna kadar
                    return False
                if box < 8:
                    return False
                pos += box
    except OSError:
        return False
    return False


def fallback_options(opts: RecordOptions, level: int) -> RecordOptions:
    """FFmpeg başlar başlamaz kapanan makineler için daha uyumlu ayarlar.

    1: yazılım kodlayıcı + gdigrab (donanım kodlayıcı ya da ddagrab gerçek kayıtta açılamıyorsa)
    2: ayrıca sessiz (ses aygıtı FFmpeg'i düşürüyorsa)
    """
    changes: dict = {}
    if level >= 1:
        changes.update(encoder=probe.SW_ENCODER, backend="gdigrab")
    if level >= 2:
        changes["audio"] = "none"
    return dataclasses.replace(opts, **changes) if changes else opts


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


AUDIO_CODEC = ["-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2"]


def build_command(
    opts: RecordOptions, plan: CapturePlan, ffmpeg: Path, output: Path,
    base: float | None = None,
) -> list[str]:
    """`base`: sesli kayıtta ortak sıfır noktası (Unix zamanı, sn). Verilmezse şimdi."""
    if plan.has_audio:
        return _build_with_audio(opts, plan, ffmpeg, output, base or time.time())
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
    cmd += ["-fps_mode", "cfr", *MP4_ARGS, str(output)]
    return cmd


def _build_with_audio(
    opts: RecordOptions, plan: CapturePlan, ffmpeg: Path, output: Path, base: float
) -> list[str]:
    """Sesli kayıt: tek filtre grafiği, tüm girişler duvar saatiyle zamanlanır.

    Senkron: her giriş duvar saati (Unix zamanı) zaman damgası alır; ddagrab'da setpts=RTCTIME.
    -copyts FFmpeg'in her girişi ayrı ayrı sıfıra çekmesini engeller. Filtrelerde hepsinden aynı
    `base` (kayıt başlarkenki Unix zamanı) çıkarılır: akışlar ortak bir sıfıra göre hizalanır.
    Ses başı sessizlikle (first_pts=0), görüntü başı ilk kareyle doldurulur.
    """
    mouse = "1" if opts.draw_mouse else "0"
    even = "crop=trunc(iw/2)*2:trunc(ih/2)*2"
    shift = f"PTS-{base:.6f}/TB"
    r = plan.region
    cmd = [str(ffmpeg), "-hide_banner", "-y", "-loglevel", "info"]
    graph: list[str] = []
    idx = 0

    if plan.backend == "ddagrab":
        src = f"ddagrab=output_idx={plan.output}:framerate={plan.fps}:draw_mouse={mouse}"
        if r:
            src += f":offset_x={r.x}:offset_y={r.y}:video_size={r.width}x{r.height}"
        cmd += [
            "-init_hw_device", f"d3d11va=ekran_gpu:{plan.adapter}",
            "-filter_hw_device", "ekran_gpu",
        ]
        graph.append(
            f"{src},hwdownload,format=bgra,{even},"
            f"setpts=(RTCTIME-{base * 1e6:.0f})/(1000000*TB)[v]"
        )
    else:
        cmd += ["-f", "gdigrab", "-framerate", str(plan.fps), "-draw_mouse", mouse,
                "-use_wallclock_as_timestamps", "1"]
        if r and not plan.window:
            cmd += [
                "-offset_x", str(r.x), "-offset_y", str(r.y),
                "-video_size", f"{r.width}x{r.height}",
            ]
        cmd += ["-i", f"title={plan.window}" if plan.window else "desktop"]
        graph.append(f"[0:v]{even},setpts={shift}[v]")
        idx = 1

    labels: list[str] = []
    if plan.system_audio:
        cmd += audio_mod.pipe_input_args(plan.pipe_path or "", plan.audio_rate, plan.audio_channels)
        labels.append(f"[{idx}:a]")
        idx += 1
    if plan.mic:
        cmd += audio_mod.mic_input_args(plan.mic)
        # Seviye ölçümü (çubuktaki gösterge) ve kayıt sırasında sessize alma (volume@mic)
        labels.append(f"[{idx}:a]{MIC_METER},volume@mic={0 if opts.mic_muted else 1},")
        idx += 1

    # Ortak sıfıra kaydır; boşlukları sessizlikle doldur (başı dahil), taşmayı kırp;
    # karıştırmadan önce biçimleri eşitle
    norm = (
        f"asetpts={shift},aresample=async=1:min_hard_comp=0.100:first_pts=0,"
        "aformat=sample_rates=48000:channel_layouts=stereo"
    )
    if len(labels) == 1:
        graph.append(f"{labels[0]}{norm}[a]")
    else:
        graph += [f"{lbl}{norm}[a{i}]" for i, lbl in enumerate(labels)]
        graph.append("[a0][a1]amix=inputs=2:duration=longest:normalize=0[a]")

    cmd += ["-filter_complex", ";".join(graph), "-map", "[v]", "-map", "[a]", "-copyts"]
    cmd += encoder_args(plan.encoder, opts.quality, opts.x264_preset)
    cmd += AUDIO_CODEC
    cmd += ["-fps_mode", "cfr", *MP4_ARGS, str(output)]
    return cmd


STARTUP_WAIT = 20.0  # ilerleme satırı hiç gelmezse süreden bu kadar sonra yine durdur


def _lines(stream):
    """\n ya da \r ile biten satırlar (FFmpeg ilerleme satırını \r ile yeniler)."""
    buf = b""
    while chunk := stream.read1(4096) if hasattr(stream, "read1") else stream.read(1):
        buf += chunk
        *done, buf = re.split(rb"(?<=[\r\n])", buf)
        yield from (x for x in done if x)
    if buf:
        yield buf


def error_tail(log: str, limit: int = 8) -> str:
    """Hata mesajı için FFmpeg çıktısının özü: kodlayıcı istatistikleri değil, hata satırları."""
    lines = [x for x in log.strip().splitlines()
             if x.strip() and not re.match(r"\[(libx264|aac|h264_\w+|hevc_\w+) @ [0-9a-fx]+\]", x)]
    errors = [x for x in lines if re.search(r"error|failed|invalid|could not|cannot|unable", x, re.IGNORECASE)]
    picked = errors[-limit:] or lines[-limit:]
    return "\n".join(picked)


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
            raise RecorderError(t(f"Bilinmeyen yakalama yöntemi: {self.opts.backend}",
                                   f"Unknown capture method: {self.opts.backend}"))
        self.ffmpeg = ffmpeg or find_ffmpeg()
        self.output = self.opts.output or default_output()
        if self.opts.audio not in audio_mod.AUDIO_MODES:
            raise RecorderError(t(f"Bilinmeyen ses seçeneği: {self.opts.audio}", f"Unknown audio option: {self.opts.audio}"))
        self.warnings: list[str] = []
        self.monitor: Monitor | None = None
        self.plan = self._with_audio(self._plan())
        self._proc: subprocess.Popen[bytes] | None = None
        self._loopback: audio_mod.LoopbackStream | None = None
        self._timer: threading.Thread | None = None
        self._timer_cancel = threading.Event()
        self._stop_at: float | None = None  # sesli kayıtta: görüntü girişi açılınca bu kadar sn sonra dur
        self._q_sent = False
        self._stdin_lock = threading.Lock()
        self.mic_level: float | None = None   # son ölçülen mikrofon seviyesi (dBFS)
        self.mic_muted = self.opts.mic_muted
        self._t0 = 0.0
        self._base: float | None = None
        self._cut_at: float | None = None

    # --- seçim -----------------------------------------------------------

    def _pick_monitor(self, monitors: list[Monitor]) -> Monitor | None:
        o = self.opts
        if o.monitor is not None:
            if not 0 <= o.monitor < len(monitors):
                raise RecorderError(
                    t(f"Monitör {o.monitor} yok; {len(monitors)} monitör bulundu (0-{len(monitors) - 1}).",
                      f"No monitor {o.monitor}; found {len(monitors)} monitors (0-{len(monitors) - 1}).")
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
                raise RecorderError(t("Monitör bulunamadı.", "No monitor found."))
            msg = t("Alan tek bir monitörün içinde değil; gdigrab kullanılıyor.",
                    "Area is not inside a single monitor; using gdigrab.")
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
            raise RecorderError(t(f"ddagrab açılamadı ({mon.adapter_name}): {err}",
                                   f"ddagrab could not start ({mon.adapter_name}): {err}"))
        plan = self._gdigrab(desktop)
        self.warnings.append(t(
            f"ddagrab bu monitörün ekran kartında açılamadı ({mon.adapter_name}: {err}). "
            f"gdigrab'a geçildi; akıcı kalsın diye {plan.fps} kare/sn kaydediliyor. "
            "Olası sebep: Uzak Masaüstü ya da Direct3D 11 desteklemeyen ekran kartı.",
            f"ddagrab could not start on this monitor's graphics card ({mon.adapter_name}: {err}). "
            f"Switched to gdigrab; recording at {plan.fps} fps to keep it smooth. "
            "Likely cause: Remote Desktop or a graphics card without Direct3D 11 support.",
        ))
        return plan

    def _with_audio(self, plan: CapturePlan) -> CapturePlan:
        mode = self.opts.audio
        system = mode in ("system", "both")
        want_mic = mode in ("mic", "both")
        changes: dict = {}
        if system:
            dev = audio_mod.loopback_device()
            if dev:
                changes.update(system_audio=True, audio_rate=dev.rate,
                               audio_channels=dev.channels, pipe_path=audio_mod.new_pipe_path())
            else:
                self.warnings.append(t("Hoparlör bulunamadı; sistem sesi kaydedilmeyecek.",
                                       "No speaker found; system audio won't be recorded."))
        if want_mic:
            mic = self.opts.mic_device or audio_mod.pick_mic(str(self.ffmpeg))
            if mic:
                changes["mic"] = mic
            else:
                self.warnings.append(t("Mikrofon bulunamadı; mikrofon kaydedilmeyecek.",
                                       "No microphone found; microphone won't be recorded."))
        return dataclasses.replace(plan, **changes) if changes else plan

    def _encoder(self) -> str:
        if self.opts.encoder != "auto":
            return self.opts.encoder
        enc = probe.pick_encoder(self.ffmpeg)
        if enc == probe.SW_ENCODER:
            msg = t(
                "Donanım kodlayıcı (NVENC/QSV/AMF) bulunamadı; libx264 kullanılıyor "
                "(işlemci kullanımı daha yüksek).",
                "No hardware encoder (NVENC/QSV/AMF) found; using libx264 (higher CPU usage).",
            )
            if msg not in self.warnings:
                self.warnings.append(msg)
        return enc

    # --- çalışma ---------------------------------------------------------

    @property
    def running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def command(self) -> list[str]:
        return build_command(self.opts, self.plan, self.ffmpeg, self.output, self._base)

    def start(self) -> None:
        if self.running:
            raise RecorderError(t("Kayıt zaten sürüyor.", "Recording is already running."))
        self.output.parent.mkdir(parents=True, exist_ok=True)
        p = self.plan
        if p.system_audio:
            dev = audio_mod.loopback_device()
            if dev is None:
                raise RecorderError(t("Hoparlör bulunamadı; sistem sesi kaydedilemiyor.",
                                       "No speaker found; system audio can't be recorded."))
            # Kanal FFmpeg başlamadan var olmalı; FFmpeg onu dosya gibi açar
            self._loopback = audio_mod.LoopbackStream(dev, p.pipe_path or "")
            self._loopback.open()
        self._t0 = time.monotonic()
        self._base = time.time()  # sesli kayıtta tüm akışların ortak sıfırı
        try:
            self._proc = subprocess.Popen(
                self.command(),
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                creationflags=_NO_WINDOW,
            )
        except OSError:
            self._close_audio()
            raise
        # stderr'i ayrı iş parçacığında oku: kanal dolup FFmpeg tıkanmasın, ve wait()
        # communicate() kullanmasın (communicate stdin'i kapatır; 'q' gönderilemez olur)
        self._stderr_chunks: list[bytes] = []
        self._stderr_thread = threading.Thread(
            target=self._drain_stderr, name="ekran-ffmpeg-log", daemon=True
        )
        self._stderr_thread.start()
        if self._loopback:
            self._loopback.start()
        if p.has_audio and self.opts.duration:
            # Sesli kayıtta -t kullanılamıyor (duvar saati zaman damgaları); süreyi biz uygularız.
            # Saat görüntü girişi açılınca ("Input #0") başlar: ağır yükte FFmpeg'in açılışı saniyeler
            # sürebildiği için başlatma anından saymak kaydı kısa bırakıyordu. İlerleme satırındaki
            # "time=" de olmaz: kodlama geride kalınca yakalanandan az gösterir, kayıt uzar.
            self._stop_at = self.opts.duration
            self._timer = threading.Thread(target=self._quit_after,
                                           args=(self.opts.duration + STARTUP_WAIT,),
                                           name="ekran-sure", daemon=True)  # ilerleme gelmezse yedek
            self._timer.start()

    def _write_stdin(self, data: bytes) -> bool:
        with self._stdin_lock:
            if self._proc and self._proc.poll() is None and self._proc.stdin:
                try:
                    self._proc.stdin.write(data)
                    self._proc.stdin.flush()
                    return True
                except (OSError, ValueError):
                    pass  # süreç zaten kapanıyor ya da giriş kapandı
        return False

    def _send_quit(self) -> None:
        if self._q_sent:
            return
        self._q_sent = True
        self._write_stdin(b"q")

    def set_mic_muted(self, muted: bool) -> bool:
        """Kayıt sürerken mikrofonu sessize al / aç (FFmpeg'in 'c' komutuyla volume@mic)."""
        if not self.plan.mic or self._q_sent:
            return False
        if self._write_stdin(f"cvolume@mic -1 volume {0 if muted else 1}\n".encode()):
            self.mic_muted = muted
            _log.info("Mikrofon %s", "sessize alındı" if muted else "açıldı")
            return True
        return False

    def _quit_after(self, seconds: float, cancel: threading.Event | None = None) -> None:
        if not (cancel or self._timer_cancel).wait(seconds):
            self._send_quit()

    def _drain_stderr(self) -> None:
        stream = self._proc.stderr if self._proc else None
        if stream is None:
            return
        # Satır satır (\r ile biten ilerleme satırları dahil): seviye satırları saklanmaz
        # (uzun kayıtta günlük şişmesin), değeri tutulur
        for line in _lines(stream):
            if b"Parsed_ametadata" in line:
                if m := _LEVEL_RE.search(line):
                    v = m.group(1)
                    self.mic_level = -120.0 if v.endswith(b"inf") else max(-120.0, float(v))
                continue
            if self._stop_at is not None and line.startswith(b"Input #0"):
                seconds, self._stop_at = self._stop_at, None
                self._timer_cancel.set()  # yedek zamanlayıcı gerekmedi
                threading.Thread(target=self._quit_after, args=(seconds, threading.Event()),
                                 name="ekran-sure", daemon=True).start()
            self._stderr_chunks.append(line)

    def _close_audio(self) -> None:
        self._timer_cancel.set()
        if self._loopback:
            self._loopback.close()
            if self._loopback.error:
                self.warnings.append(t(f"Sistem sesi kaydında sorun: {self._loopback.error}",
                                       f"Problem recording system audio: {self._loopback.error}"))

    def stop(self, timeout: float = 15) -> RecordResult:
        """Kaydı düzgünce bitir: FFmpeg'e 'q' gönder ki MP4 dosyası kapansın."""
        if self.plan.has_audio and self._base is not None and not self._q_sent:
            # Sesli kayıtta zaman damgaları _base'e göre: istek anı videoda tam bu saniye
            self._cut_at = max(0.0, time.time() - self._base)
        if self._loopback and not self._q_sent and self.running:
            # Ses kodlayıcı ilk veriyle açılır; veri akmadan 'q' gelirse FFmpeg hata verip MP4 yazamaz
            t0 = time.monotonic()
            ok = self._loopback.wait_first_data(AUDIO_START_WAIT_S)
            waited = time.monotonic() - t0
            if waited > 0.05 or not ok:
                _log.info("Durdurmadan önce ses akışının başlaması beklendi: %.1f sn, başladı=%s",
                          waited, ok)
        self._send_quit()
        return self.wait(timeout)

    def wait(self, timeout: float | None = None) -> RecordResult:
        if not self._proc:
            raise RecorderError(t("Kayıt başlatılmadı.", "Recording was not started."))
        try:
            self._proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            self._proc.kill()
            self._proc.wait()
        finally:
            self._close_audio()
        self._stderr_thread.join(5)
        if self._proc.stdin:
            try:
                self._proc.stdin.close()
            except OSError:
                pass
        log = b"".join(self._stderr_chunks).decode("utf-8", "replace")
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
            cut_at=self._cut_at,
        )
        empty = self.output.is_file() and self.output.stat().st_size == 0
        if empty:
            # FFmpeg dosyayı açıp tek kare yazamadan kapandı; açılmayan 0 KB dosya klasörde kalmasın
            try:
                self.output.unlink()
            except OSError:
                _log.warning("Boş kayıt dosyası silinemedi: %s", self.output)
        failed = result.returncode != 0 or empty or not self.output.is_file()
        if failed and self.output.is_file() and not mp4_complete(self.output):
            # Hatayla kesilen kayıttan kalan, `moov`suz (oynatılamaz) dosya klasörde kalmasın
            size = self.output.stat().st_size
            try:
                self.output.unlink()
                _log.warning("Yarım kalan kayıt silindi: %s (%d bayt)", self.output, size)
            except OSError:
                _log.warning("Yarım kalan kayıt silinemedi: %s", self.output)
        if failed:
            if self._loopback:
                _log.warning("FFmpeg hata verdi; ses akışından FFmpeg'e yazılan bayt: %d",
                             self._loopback.bytes_written)
            tail = error_tail(log)
            raise RecorderError(t(f"FFmpeg hata verdi (kod {result.returncode}):\n{tail}",
                                   f"FFmpeg failed (code {result.returncode}):\n{tail}"))
        return result
