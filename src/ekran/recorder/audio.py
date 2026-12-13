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
from dataclasses import dataclass
from functools import lru_cache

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
    p = pa.PyAudio()
    try:
        info = p.get_default_wasapi_loopback()
    except (OSError, LookupError):
        return None
    finally:
        p.terminate()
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
    p = pa.PyAudio()
    try:
        api = p.get_host_api_info_by_type(pa.paWASAPI)
        idx = api.get("defaultInputDevice", -1)
        return str(p.get_device_info_by_index(idx)["name"]) if idx >= 0 else None
    except (OSError, LookupError):
        return None
    finally:
        p.terminate()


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


# --- adlandırılmış kanal + loopback akışı ---------------------------------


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
            raise OSError(ctypes.get_last_error(), f"Adlandırılmış kanal açılamadı: {path}")
        self._written = wintypes.DWORD()
        self._ctypes = ctypes

    def connect(self) -> None:
        """FFmpeg bağlanana kadar bekle."""
        ERROR_PIPE_CONNECTED = 535
        if not self._k.ConnectNamedPipe(self._h, None):
            err = self._ctypes.get_last_error()
            if err != ERROR_PIPE_CONNECTED:
                raise OSError(err, "Kanala bağlanılamadı")

    def write(self, data: bytes) -> None:
        if not self._k.WriteFile(self._h, data, len(data), self._ctypes.byref(self._written), None):
            raise OSError(self._ctypes.get_last_error(), "Kanala yazılamadı")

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

    def open(self) -> None:
        self._pipe = _NamedPipe(self.path)

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="ekran-ses", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        import pyaudiowpatch as pa

        d = self.device
        frames = d.rate * CHUNK_MS // 1000
        p = pa.PyAudio()
        keepalive = stream = None
        try:
            self._pipe.connect()
            if self._stop.is_set():
                return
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
            stream = p.open(format=pa.paInt16, channels=d.channels, rate=d.rate, input=True,
                            input_device_index=d.index, frames_per_buffer=frames)
            while not self._stop.is_set():
                data = stream.read(frames, exception_on_overflow=False)
                self._pipe.write(data)
                self.bytes_written += len(data)
        except OSError as e:
            # FFmpeg kapanınca kanal kapanır (109 kırık kanal, 232 kanal kapanıyor): normal bitiş
            if self._stop.is_set() or e.errno in (109, 232):
                log.info("Sistem sesi akışı bitti")
            else:
                self.error = str(e)
                log.warning("Sistem sesi akışı kesildi: %s", e)
        finally:
            for s in (stream, keepalive):
                if s is not None:
                    try:
                        s.stop_stream()
                        s.close()
                    except OSError:
                        pass
            p.terminate()

    def close(self, timeout: float = 3) -> None:
        self._stop.set()
        if self._pipe:
            self._pipe.unblock_connect()
        if self._thread:
            self._thread.join(timeout)
        if self._pipe:
            self._pipe.close()
            self._pipe = None

