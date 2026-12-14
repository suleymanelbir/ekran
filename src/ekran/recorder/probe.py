"""Bu makinede neyin çalıştığını yoklar: monitörler ve bağlı oldukları ekran kartları,
ddagrab, donanım kodlayıcılar.

FFmpeg yoklamaları küçük denemelerdir (1-5 kare) ve süreç boyunca önbelleğe alınır.
"""

from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from ekran.i18n import t

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Donanım kodlayıcılar, denenme sırasıyla; hiçbiri açılmazsa libx264
HW_ENCODERS = ("h264_nvenc", "h264_qsv", "h264_amf")
SW_ENCODER = "libx264"


# --- monitörler ----------------------------------------------------------


@dataclass(frozen=True)
class Monitor:
    index: int          # ekran'ın verdiği sıra: birincil 0, sonra soldan sağa
    adapter: int        # DXGI ekran kartı sırası (= FFmpeg d3d11va aygıt numarası)
    output: int         # kartın içindeki çıkış sırası (= ddagrab output_idx)
    adapter_name: str
    device: str         # \\.\DISPLAY1
    x: int              # sanal masaüstündeki konum (fiziksel piksel)
    y: int
    width: int
    height: int
    primary: bool

    def contains(self, x: int, y: int, width: int, height: int) -> bool:
        return (
            x >= self.x and y >= self.y
            and x + width <= self.x + self.width and y + height <= self.y + self.height
        )


def _set_dpi_aware() -> None:
    import ctypes

    try:
        # DPI ölçeklemesinden etkilenmeyen gerçek piksel değerleri için
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (AttributeError, OSError):
        pass  # zaten ayarlıysa (ör. Qt ayarladıysa) hata verir; sorun değil


def _dxgi_outputs() -> list[tuple[int, int, str, str, int, int, int, int]]:
    """DXGI ile (kart, çıkış, kart adı, aygıt adı, x, y, g, y) listesi.

    FFmpeg'in d3d11va aygıt numarası da aynı EnumAdapters sırasını kullanır.
    """
    import ctypes
    from ctypes import POINTER, byref, c_long, c_uint, c_void_p, wintypes

    class GUID(ctypes.Structure):
        _fields_ = [("d1", ctypes.c_ulong), ("d2", ctypes.c_ushort),
                    ("d3", ctypes.c_ushort), ("d4", ctypes.c_ubyte * 8)]

    class ADAPTER_DESC(ctypes.Structure):
        _fields_ = [("Description", wintypes.WCHAR * 128), ("VendorId", c_uint),
                    ("DeviceId", c_uint), ("SubSysId", c_uint), ("Revision", c_uint),
                    ("DedicatedVideoMemory", ctypes.c_size_t),
                    ("DedicatedSystemMemory", ctypes.c_size_t),
                    ("SharedSystemMemory", ctypes.c_size_t), ("AdapterLuid", ctypes.c_int64)]

    class OUTPUT_DESC(ctypes.Structure):
        _fields_ = [("DeviceName", wintypes.WCHAR * 32), ("Desktop", wintypes.RECT),
                    ("Attached", wintypes.BOOL), ("Rotation", c_uint),
                    ("Monitor", wintypes.HMONITOR)]

    def method(obj: c_void_p, index: int, *argtypes):
        vtbl = ctypes.cast(obj, POINTER(POINTER(c_void_p))).contents
        fn = ctypes.WINFUNCTYPE(c_long, c_void_p, *argtypes)(vtbl[index])
        return lambda *a: fn(obj, *a)

    def release(obj: c_void_p) -> None:
        method(obj, 2)()  # IUnknown::Release

    iid = GUID(0x770AAE78, 0xF26F, 0x4DBA,
               (ctypes.c_ubyte * 8)(0xA8, 0x29, 0x25, 0x3C, 0x83, 0xD1, 0xB3, 0x87))
    factory = c_void_p()
    dxgi = ctypes.windll.dxgi
    if dxgi.CreateDXGIFactory1(byref(iid), byref(factory)) != 0:
        return []
    found = []
    try:
        a = 0
        while True:
            adapter = c_void_p()
            # IDXGIFactory::EnumAdapters (7); liste bitince DXGI_ERROR_NOT_FOUND döner
            if method(factory, 7, c_uint, POINTER(c_void_p))(a, byref(adapter)) != 0:
                break
            try:
                adesc = ADAPTER_DESC()
                method(adapter, 8, POINTER(ADAPTER_DESC))(byref(adesc))  # GetDesc
                o = 0
                while True:
                    out = c_void_p()
                    # IDXGIAdapter::EnumOutputs (7)
                    if method(adapter, 7, c_uint, POINTER(c_void_p))(o, byref(out)) != 0:
                        break
                    try:
                        odesc = OUTPUT_DESC()
                        method(out, 7, POINTER(OUTPUT_DESC))(byref(odesc))  # GetDesc
                        r = odesc.Desktop
                        if odesc.Attached:
                            found.append((a, o, adesc.Description, odesc.DeviceName,
                                          r.left, r.top, r.right - r.left, r.bottom - r.top))
                    finally:
                        release(out)
                    o += 1
            finally:
                release(adapter)
            a += 1
    finally:
        release(factory)
    return found


def list_monitors() -> list[Monitor]:
    """Masaüstüne bağlı monitörler; birincil önce. Windows dışında ya da hata olursa []."""
    if sys.platform != "win32":
        return []
    _set_dpi_aware()
    try:
        raw = _dxgi_outputs()
    except OSError:
        return []
    raw.sort(key=lambda t: (not (t[4] == 0 and t[5] == 0), t[4], t[5]))
    return [
        Monitor(i, a, o, name, dev, x, y, w, h, primary=(x == 0 and y == 0))
        for i, (a, o, name, dev, x, y, w, h) in enumerate(raw)
    ]


def primary_monitor_size() -> tuple[int, int] | None:
    """Birincil monitörün fiziksel piksel boyutu (DXGI okunamazsa yedek yol)."""
    if sys.platform != "win32":
        return None
    import ctypes

    _set_dpi_aware()
    w = ctypes.windll.user32.GetSystemMetrics(0)  # SM_CXSCREEN
    h = ctypes.windll.user32.GetSystemMetrics(1)  # SM_CYSCREEN
    return (w, h) if w > 0 and h > 0 else None


# --- FFmpeg yoklamaları --------------------------------------------------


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


def ddagrab_input_args(adapter: int, source: str, filters: list[str]) -> list[str]:
    """ddagrab'ı belirli bir ekran kartında çalıştıran FFmpeg argümanları.

    `-f lavfi -i ddagrab` biçiminde -filter_hw_device dikkate alınmaz ve ddagrab her zaman
    ilk karta gider; bu yüzden -filter_complex kullanılır.
    """
    return [
        "-init_hw_device", f"d3d11va=ekran_gpu:{adapter}",
        "-filter_hw_device", "ekran_gpu",
        "-filter_complex", ",".join([source, *filters]),
    ]


@lru_cache(maxsize=16)
def ddagrab_error(ffmpeg: str, adapter: int = 0, output: int = 0) -> str | None:
    """ddagrab bu kart/çıkışta çalışıyorsa None, çalışmıyorsa hata satırı."""
    ok, err = _run(
        ffmpeg,
        [*ddagrab_input_args(adapter, f"ddagrab=output_idx={output}:framerate=30",
                             ["hwdownload", "format=bgra"]),
         "-frames:v", "1", "-f", "null", "-"],
    )
    if ok:
        return None
    lines = [ln for ln in err.splitlines() if ln.strip()]
    # "Failed creating internal buffer texture" gibi asıl sebep satırını öne al
    for ln in lines:
        if "Failed" in ln:
            return ln.split("] ", 1)[-1]
    return lines[-1] if lines else t("bilinmeyen hata", "unknown error")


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
