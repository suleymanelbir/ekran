"""Ses kaynakları.

- Mikrofon: FFmpeg dshow girişi (`-f dshow -i audio=AD`).
- Sistem sesi: WASAPI loopback. FFmpeg'in Windows derlemelerinde WASAPI girişi olmadığı için
  ses Python'da (PyAudioWPatch) yakalanır ve adlandırılmış kanal (named pipe) üzerinden canlı olarak
  FFmpeg'e ham PCM olarak akıtılır.

Senkron: tüm girişler `-use_wallclock_as_timestamps 1` ile duvar saati zaman damgası alır;
motor `-copyts` ile bunları korur ve dosyanın tamamını birlikte sıfıra kaydırır.

WASAPI loopback hiçbir şey çalmıyorken veri vermez. FFmpeg o zaman ses beklerken görüntüyü de
bekletir. Bunu önlemek için aynı hoparlöre sürekli sessizlik çalınır (OBS de böyle yapar).
"""

from __future__ import annotations

import itertools
import logging
import os
import re
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

from ekran.i18n import t

log = logging.getLogger(__name__)

AUDIO_MODES = ("none", "mic", "system", "both")
CHUNK_MS = 10  # kanala her seferinde yazılan ses (küçük tutmak gecikmeyi azaltır)
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_pipe_counter = itertools.count(1)


@dataclass(frozen=True)
class LoopbackDevice:
    name: str
    index: int
    rate: int
    channels: int


# --- yoklamalar ----------------------------------------------------------


# PortAudio'nun başlatma/kapatma çağrıları iş parçacığı güvenli değil (bellek erişim ihlali gördük):
# yoklama ve yakalama iş parçacıkları PyAudio'yu aynı anda açıp kapatamasın.
_PA_LOCK = threading.RLock()


def _pa_open(pa):
    with _PA_LOCK:
        return pa.PyAudio()


def _pa_close(p) -> None:
    with _PA_LOCK:
        p.terminate()


@lru_cache(maxsize=1)
def loopback_device() -> LoopbackDevice | None:
    """Varsayılan hoparlörün WASAPI loopback aygıtı; yoksa None."""
    if sys.platform != "win32":
        return None
    try:
        import pyaudiowpatch as pa
    except ImportError:
        log.warning("PyAudioWPatch yok; sistem sesi kaydedilemez")
        return None
    p = _pa_open(pa)
    try:
        info = p.get_default_wasapi_loopback()
    except (OSError, LookupError):
        return None
    finally:
        _pa_close(p)
    return LoopbackDevice(
        name=str(info["name"]),
        index=int(info["index"]),
        rate=int(info["defaultSampleRate"]),
        channels=max(1, int(info["maxInputChannels"])),
    )


_DSHOW_AUDIO = re.compile(r'"(?P<name>[^"]+)"\s+\(audio\)')


def parse_dshow_devices(output: str) -> list[str]:
    """`ffmpeg -list_devices true -f dshow -i dummy` çıktısından ses aygıtı adları."""
    return [m.group("name") for m in _DSHOW_AUDIO.finditer(output)]


@lru_cache(maxsize=4)
def dshow_audio_devices(ffmpeg: str) -> tuple[str, ...]:
    try:
        p = subprocess.run(
            [ffmpeg, "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"],
            check=False, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=15, creationflags=_NO_WINDOW,
        )
    except (subprocess.TimeoutExpired, OSError):
        return ()
    return tuple(parse_dshow_devices(p.stderr))


def _default_mic_name() -> str | None:
    """Windows'un varsayılan kayıt aygıtının adı (WASAPI); yoksa None."""
    try:
        import pyaudiowpatch as pa
    except ImportError:
        return None
    p = _pa_open(pa)
    try:
        api = p.get_host_api_info_by_type(pa.paWASAPI)
        idx = api.get("defaultInputDevice", -1)
        return str(p.get_device_info_by_index(idx)["name"]) if idx >= 0 else None
    except (OSError, LookupError):
        return None
    finally:
        _pa_close(p)


def pick_mic(ffmpeg: str) -> str | None:
    """Kaydedilecek mikrofon: Windows'un varsayılanı dshow'da varsa o, yoksa ilk aygıt."""
    devices = dshow_audio_devices(ffmpeg)
    if not devices:
        return None
    default = _default_mic_name()
    if default:
        for d in devices:
            if d == default or d.startswith(default) or default.startswith(d):
                return d
    return devices[0]


# --- FFmpeg giriş argümanları ----------------------------------------------


def mic_input_args(device: str) -> list[str]:
    return [
        "-f", "dshow", "-audio_buffer_size", "50",
        "-use_wallclock_as_timestamps", "1",
        "-i", f"audio={device}",
    ]


def pipe_input_args(path: str, rate: int, channels: int) -> list[str]:
    return [
        # FFmpeg 7+ her girişi kendi iş parçacığında okur; -thread_queue_size artık çıkış seçeneği
        "-f", "s16le", "-ar", str(rate), "-ac", str(channels),
        "-use_wallclock_as_timestamps", "1",
        "-i", path,
    ]


def new_pipe_path() -> str:
    return rf"\\.\pipe\ekran_ses_{os.getpid()}_{next(_pipe_counter)}"


# --- varsayılan hoparlör değişimi ----------------------------------------


def default_render_id() -> str | None:
    """Windows'un varsayılan çalma aygıtının kimliği (Core Audio, IMMDeviceEnumerator).

    Çağıran iş parçacığında COM'u (MTA) başlatır; PortAudio'nun iş parçacığından çağırma.
    """
    if sys.platform != "win32":
        return None
    import ctypes
    import uuid
    from ctypes import POINTER, byref, c_void_p, c_wchar_p

    ole32 = ctypes.windll.ole32
    ole32.CoInitializeEx(None, 0)  # zaten başlatılmışsa S_FALSE; sorun değil

    class GUID(ctypes.Structure):
        _fields_ = [("b", ctypes.c_ubyte * 16)]

    def guid(text: str) -> GUID:
        g = GUID()
        ctypes.memmove(byref(g), uuid.UUID(text).bytes_le, 16)
        return g

    clsid = guid("BCDE0395-E52F-467C-8E3D-C4579291692E")  # MMDeviceEnumerator
    iid = guid("A95664D2-9614-4F35-A746-DE8DB63617E6")    # IMMDeviceEnumerator
    enum = c_void_p()
    if ole32.CoCreateInstance(byref(clsid), None, 0x17, byref(iid), byref(enum)) != 0 or not enum:
        return None

    def method(obj: c_void_p, index: int, *argtypes):
        vtbl = ctypes.cast(obj, POINTER(POINTER(c_void_p))).contents
        return ctypes.WINFUNCTYPE(ctypes.c_long, c_void_p, *argtypes)(vtbl[index])

    device = c_void_p()
    try:
        # GetDefaultAudioEndpoint(eRender=0, eConsole=0)
        if method(enum, 4, ctypes.c_int, ctypes.c_int, POINTER(c_void_p))(
                enum, 0, 0, byref(device)) != 0 or not device:
            return None
        ident = c_wchar_p()
        try:
            if method(device, 5, POINTER(c_wchar_p))(device, byref(ident)) != 0:  # GetId
                return None
            value = ident.value
            ole32.CoTaskMemFree(ident)
            return value
        finally:
            method(device, 2)(device)  # Release
    finally:
        method(enum, 2)(enum)


class DefaultDeviceWatcher:
    """Varsayılan hoparlörü saniyede bir yoklar; değişince `changed` olayını kurar."""

    def __init__(self, interval: float = 1.0, probe=default_render_id):
        self.interval = interval
        self._probe = probe
        self.changed = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.current: str | None = None

    def start(self) -> None:
        try:
            self.current = self._probe()
        except OSError:
            self.current = None
        self._thread = threading.Thread(target=self._run, name="ekran-aygit", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        while not self._stop.wait(self.interval):
            try:
                now = self._probe()
            except OSError:
                continue
            if now and now != self.current:
                log.info("Varsayılan hoparlör değişti")
                self.current = now
                self.changed.set()

    def stop(self) -> None:
        self._stop.set()


class PcmConverter:
    """s16 PCM'i (kanal sayısı, örnekleme hızı) hedef biçime çevirir; parçalar arası durumlu.

    Aygıt değişince yeni hoparlörün biçimi FFmpeg'e söylenenden farklı olabilir.
    Doğrusal ara değerleme yeterli: konuşma ve sistem sesleri için duyulur fark yok.
    """

    def __init__(self, in_rate: int, in_ch: int, out_rate: int, out_ch: int):
        self.in_rate, self.in_ch, self.out_rate, self.out_ch = in_rate, in_ch, out_rate, out_ch
        self._pos = 0.0           # bir sonraki çıktı örneğinin girişteki konumu
        self._last: list[int] | None = None  # önceki parçanın son karesi (sınırda ara değer için)

    @property
    def identity(self) -> bool:
        return self.in_rate == self.out_rate and self.in_ch == self.out_ch

    def _channels(self, frame: list[int]) -> list[int]:
        if self.in_ch == self.out_ch:
            return frame
        if self.out_ch == 1:
            return [sum(frame) // len(frame)]
        if self.in_ch == 1:
            return frame * self.out_ch
        # çok kanallıdan stereoya: ilk iki kanal (ön sol/sağ); az kanaldan çoğa: tekrar
        out = frame[: self.out_ch]
        while len(out) < self.out_ch:
            out.append(frame[len(out) % len(frame)])
        return out

    def convert(self, data: bytes) -> bytes:
        if self.identity:
            return data
        from array import array

        src = array("h")
        src.frombytes(data[: len(data) - len(data) % (2 * self.in_ch)])
        n = len(src) // self.in_ch
        frames = [self._channels(list(src[i * self.in_ch:(i + 1) * self.in_ch])) for i in range(n)]
        if self.in_rate == self.out_rate:
            out = array("h", [v for f in frames for v in f])
            return out.tobytes()
        prev = self._last or (frames[0] if frames else [0] * self.out_ch)
        seq = [prev, *frames]  # seq[k] girişteki (k-1). kare
        step = self.in_rate / self.out_rate
        out = array("h")
        pos = self._pos  # seq[1]'e göre konum (0 = bu parçanın ilk karesi)
        while pos < n - 1 + 1e-9 and n:
            k = int(pos + 1)          # seq indeksi (pos -1..)
            t = pos + 1 - k
            a, b = seq[k], seq[min(k + 1, len(seq) - 1)]
            out.extend(int(a[c] + (b[c] - a[c]) * t) for c in range(self.out_ch))
            pos += step
        self._pos = pos - n
        if frames:
            self._last = frames[-1]
        return out.tobytes()


# --- adlandırılmış kanal + loopback akışı ---------------------------------


class Pacer:
    """Kanala giden sesi duvar saatine bağlı tutar.

    Ağır yükte Windows loopback'i saniyede 48000 yerine ~1000 örnek verebiliyor; FFmpeg ses paketi
    alamayınca dosyayı hiç yazmıyor. Ses `slack` saniyeden fazla geride kalırsa araya sessizlik
    konur, geç gelen birikmiş ses ileri kaçırırsa fazlası atılır. Böylece görüntü kaybolmaz,
    ses de görüntüyle aynı zamanda kalır.
    """

    def __init__(self, rate: int, channels: int, slack: float = 0.25,
                 clock: Callable[[], float] = time.monotonic):
        self.frame = 2 * channels
        self.bytes_per_sec = rate * self.frame
        self.slack = slack
        self.clock = clock
        self.start_at: float | None = None
        self.sent = 0          # kanala yazılan bayt (gerçek ses + eklenen sessizlik)
        self.padded = 0        # eklenen sessizlik (bayt)
        self.dropped = 0       # atılan fazla ses (bayt)

    def _expected(self) -> int:
        if self.start_at is None:
            self.start_at = self.clock()
        due = round((self.clock() - self.start_at) * self.bytes_per_sec)
        return due - due % self.frame

    def fit(self, data: bytes) -> bytes:
        """Gelen ses; saatin `slack` kadar önüne geçen kısmı atılır."""
        limit = self._expected() + int(self.slack * self.bytes_per_sec)
        room = max(0, limit - self.sent)
        room -= room % self.frame
        if len(data) > room:
            self.dropped += len(data) - room
            data = data[:room]
        self.sent += len(data)
        return data

    def padding(self) -> bytes:
        """Ses `slack`'ten fazla gerideyse saate yetişecek kadar sessizlik (değilse boş)."""
        due = self._expected()
        if due - self.sent <= self.slack * self.bytes_per_sec:
            return b""
        gap = due - self.sent
        gap -= gap % self.frame
        self.sent += gap
        self.padded += gap
        return bytes(gap)


class _NamedPipe:
    """Tek bağlantılık, yalnızca yazılan Windows adlandırılmış kanalı."""

    def __init__(self, path: str, buffer_size: int = 16384):
        import ctypes
        from ctypes import wintypes

        self.path = path
        k = self._k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateNamedPipeW.restype = wintypes.HANDLE
        k.CreateNamedPipeW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                       wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
                                       wintypes.DWORD, wintypes.LPVOID]
        k.ConnectNamedPipe.argtypes = [wintypes.HANDLE, wintypes.LPVOID]
        k.WriteFile.argtypes = [wintypes.HANDLE, wintypes.LPCVOID, wintypes.DWORD,
                                ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID]
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        k.CreateFileW.restype = wintypes.HANDLE
        k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                  wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        PIPE_ACCESS_OUTBOUND, PIPE_TYPE_BYTE_WAIT = 0x2, 0x0
        self._h = k.CreateNamedPipeW(path, PIPE_ACCESS_OUTBOUND, PIPE_TYPE_BYTE_WAIT, 1,
                                     buffer_size, 0, 0, None)
        if self._h in (None, wintypes.HANDLE(-1).value):
            raise OSError(ctypes.get_last_error(), t(f"Adlandırılmış kanal açılamadı: {path}", f"Could not open named pipe: {path}"))
        self._written = wintypes.DWORD()
        self._ctypes = ctypes

    def connect(self) -> None:
        """FFmpeg bağlanana kadar bekle."""
        ERROR_PIPE_CONNECTED = 535
        if not self._k.ConnectNamedPipe(self._h, None):
            err = self._ctypes.get_last_error()
            if err != ERROR_PIPE_CONNECTED:
                raise OSError(err, t("Kanala bağlanılamadı", "Could not connect to pipe"))

    def write(self, data: bytes) -> None:
        if not self._k.WriteFile(self._h, data, len(data), self._ctypes.byref(self._written), None):
            raise OSError(self._ctypes.get_last_error(), t("Kanala yazılamadı", "Could not write to pipe"))

    def unblock_connect(self) -> None:
        """connect()'te bekleyen iş parçacığını uyandır (FFmpeg hiç bağlanmadıysa)."""
        GENERIC_READ, OPEN_EXISTING = 0x80000000, 3
        h = self._k.CreateFileW(self.path, GENERIC_READ, 0, None, OPEN_EXISTING, 0, None)
        if h not in (None, self._ctypes.c_void_p(-1).value):
            self._k.CloseHandle(h)

    def close(self) -> None:
        if self._h:
            self._k.CloseHandle(self._h)
            self._h = None


class LoopbackStream:
    """Sistem sesini yakalayıp FFmpeg'in okuduğu kanala yazar.

    Kullanım: open() FFmpeg başlamadan önce (kanal hazır olsun), start() FFmpeg başladıktan
    sonra, close() FFmpeg kapandıktan sonra.
    """

    def __init__(self, device: LoopbackDevice, path: str):
        self.device = device
        self.path = path
        self._pipe: _NamedPipe | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self.error: str | None = None
        self.bytes_written = 0
        self.switches = 0  # kayıt sırasında kaç kez yeni hoparlöre geçildi
        self.pacer = Pacer(device.rate, device.channels)
        self._lock = threading.Lock()       # kanala yazanlar: okuyucu, dolgu, durdururken sessizlik
        self._filling = threading.Event()   # aygıt açılırken saat ilerlesin, sessizlik gitsin

    def open(self) -> None:
        self._pipe = _NamedPipe(self.path)

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="ekran-ses", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        try:
            self._pipe.connect()
            if self._stop.is_set():
                return
            self.pacer.start_at = time.monotonic()  # FFmpeg kanala bağlandı: saat başlar
            # Ağır yükte aygıtı açmak saniyeler sürebilir; bu sırada ses hiç gitmezse FFmpeg dosyayı
            # yazmaz. Aygıt okunmaya başlayana kadar ayrı bir iş parçacığı sessizlik yazar.
            self._filling.set()
            filler = threading.Thread(target=self._fill, name="ekran-ses-dolgu", daemon=True)
            filler.start()
            watcher = DefaultDeviceWatcher()
            watcher.start()
            try:
                while not self._stop.is_set():
                    switched = self._capture(watcher.changed)
                    if not switched:
                        break
                    watcher.changed.clear()
                    self.switches += 1
                    log.info("Sistem sesi yeni hoparlöre geçiyor")
                    self._stop.wait(0.2)  # aygıt hata verip duruyorsa döngü işlemciyi yemesin
            finally:
                watcher.stop()
        except OSError as e:
            # FFmpeg kapanınca kanal kapanır (109 kırık kanal, 232 kanal kapanıyor): normal bitiş
            if self._stop.is_set() or e.errno in (109, 232):
                log.info("Sistem sesi akışı bitti")
            else:
                self.error = str(e)
                log.warning("Sistem sesi akışı kesildi: %s", e)

    def _capture(self, device_changed: threading.Event) -> bool:
        """Varsayılan hoparlörü yakala; aygıt değişirse True döner (yeniden açılmalı).

        Her açılışta yeni PyAudio: PortAudio aygıt listesini ancak yeniden başlatılınca yeniler.
        """
        import pyaudiowpatch as pa

        target = self.device  # FFmpeg'e söylenen biçim (kanal açıkken değişemez)
        p = _pa_open(pa)
        keepalive = stream = None
        try:
            try:
                info = p.get_default_wasapi_loopback()
            except (OSError, LookupError):
                info = None
            if info is None:
                # Hoparlör yok (ör. çıkarıldı): değişmesini bekle; dolgu sessizlik yazar
                device_changed.wait(1.0)
                return not self._stop.is_set()
            rate, ch = int(info["defaultSampleRate"]), max(1, int(info["maxInputChannels"]))
            conv = PcmConverter(rate, ch, target.rate, target.channels)
            frames = rate * CHUNK_MS // 1000
            # Hoparlöre sessizlik: loopback hiç susmasın
            out = p.get_device_info_by_index(
                p.get_host_api_info_by_type(pa.paWASAPI)["defaultOutputDevice"]
            )
            out_ch = max(1, int(out["maxOutputChannels"]))
            silence = bytes(2 * out_ch * frames)

            def feed(_in, n, _t, _s):
                return (silence if n == frames else bytes(2 * out_ch * n), pa.paContinue)

            keepalive = p.open(format=pa.paInt16, channels=out_ch, rate=int(out["defaultSampleRate"]),
                               output=True, output_device_index=out["index"],
                               frames_per_buffer=frames, stream_callback=feed)
            stream = p.open(format=pa.paInt16, channels=ch, rate=rate, input=True,
                            input_device_index=int(info["index"]), frames_per_buffer=frames)
            if not conv.identity:
                log.info("Hoparlör biçimi %d Hz/%d kanal; %d Hz/%d kanala çevriliyor",
                         rate, ch, target.rate, target.channels)
            lagging = False
            self._filling.clear()  # bundan sonra okuyucu kendisi dolduruyor
            while not self._stop.is_set():
                if device_changed.is_set():
                    return True
                try:
                    # bekletmeyen okuma: ses gelmiyorsa saat yine ilerlesin, sessizlik konsun
                    ready = stream.get_read_available() >= frames
                    data = stream.read(frames, exception_on_overflow=False) if ready else b""
                except OSError as e:
                    if self._stop.is_set():
                        return False
                    # aygıt kayboldu (kulaklık çıkarıldı): yeniden açmayı dene
                    log.info("Loopback okunamadı (%s); yeniden açılıyor", e)
                    return True
                if data:
                    data = conv.convert(data)
                    with self._lock:
                        self._write(self.pacer.fit(data))
                    continue
                with self._lock:
                    pad = self.pacer.padding()
                    self._write(pad)
                if pad and not lagging:
                    lagging = True
                    log.warning("Sistem sesi gecikiyor (bilgisayar yoğun); boşluklar sessizlikle dolduruluyor")
                self._stop.wait(CHUNK_MS / 2000)
            return False
        finally:
            self._filling.set()  # aygıt yeniden açılırken de dolgu sürsün
            for st in (stream, keepalive):
                if st is not None:
                    try:
                        st.stop_stream()
                        st.close()
                    except OSError:
                        pass
            _pa_close(p)

    def wait_first_data(self, timeout: float) -> bool:
        """İlk ses verisi FFmpeg'e yazılana kadar bekle (True: veri aktı).

        Kayıt başlar başlamaz durdurulursa FFmpeg ses kodlayıcıyı hiç açamadan EOF görür
        ("Could not open encoder before EOF") ve MP4 yazılmaz; önce ilk veri gitmeli.
        """
        end = time.monotonic() + timeout
        while self.bytes_written == 0 and time.monotonic() < end:
            if self.error or not (self._thread and self._thread.is_alive()):
                break
            time.sleep(0.05)
        if self.bytes_written == 0:
            self._prime_silence()
        return self.bytes_written > 0

    def _prime_silence(self) -> None:
        """Ses hiç akmadıysa (ağır yük, aygıt takılması) 0,2 sn sessizlik yaz: kodlayıcı açılsın, video kaybolmasın."""
        if self._pipe is None:
            return
        data = bytes(2 * self.device.channels * self.device.rate // 5)
        with self._lock:
            if self.bytes_written:
                return
            try:
                self._write(data)
            except OSError as e:
                log.warning("Sessizlik yazılamadı: %s", e)
                return
            self.pacer.sent += len(data)  # sayaç da bilsin; yoksa dolgu aynı süreyi bir daha yazar
            self.pacer.padded += len(data)
            log.warning("Sistem sesi akmadı; kodlayıcıyı açmak için sessizlik yazıldı")

    def _fill(self) -> None:
        try:
            while not self._stop.wait(0.05):
                if self._filling.is_set():
                    with self._lock:
                        self._write(self.pacer.padding())
        except OSError:
            pass  # kanal kapandı: okuyucu iş parçacığı durumu bildirir

    def _write(self, data: bytes) -> None:
        if data:
            self._pipe.write(data)
            self.bytes_written += len(data)

    def close(self, timeout: float = 3) -> None:
        self._stop.set()
        if self.pacer.padded or self.pacer.dropped:
            log.info("Sistem sesi: %.1f sn sessizlik eklendi, %.1f sn fazla ses atıldı",
                     self.pacer.padded / self.pacer.bytes_per_sec, self.pacer.dropped / self.pacer.bytes_per_sec)
        if self._pipe:
            self._pipe.unblock_connect()
        if self._thread:
            self._thread.join(timeout)
        if self._pipe:
            self._pipe.close()
            self._pipe = None

