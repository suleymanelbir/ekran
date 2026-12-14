"""Gizli ayarları (webhook belirteci, S3 gizli anahtarı) diskte şifreli tutar.

Windows DPAPI (CryptProtectData): şifre, oturum açan Windows kullanıcısına bağlıdır; ayarlar
dosyası kopyalansa bile başka hesapta ya da bilgisayarda çözülemez. Diskte "dpapi:<base64>"
olarak durur. Eski sürümlerin düz metin değerleri olduğu gibi okunur, sonraki kayıtta şifrelenir.
"""

from __future__ import annotations

import base64
import logging
import sys

log = logging.getLogger(__name__)

PREFIX = "dpapi:"
_ENTROPY = b"ekran-ayarlar-v1"  # yalnız bu uygulamanın çözebilmesi için ek tuz


def available() -> bool:
    return sys.platform == "win32"


def _blob_cls():
    import ctypes
    from ctypes import wintypes

    class DataBlob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    return DataBlob


def _call(fn_name: str, data: bytes) -> bytes:
    import ctypes

    DataBlob = _blob_cls()
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    fn = getattr(crypt32, fn_name)
    fn.argtypes = [ctypes.POINTER(DataBlob), ctypes.c_void_p, ctypes.POINTER(DataBlob),
                   ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(DataBlob)]
    fn.restype = ctypes.c_int
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    buf_in = ctypes.create_string_buffer(data, len(data))
    buf_ent = ctypes.create_string_buffer(_ENTROPY, len(_ENTROPY))
    blob_in = DataBlob(len(data), ctypes.cast(buf_in, ctypes.POINTER(ctypes.c_char)))
    blob_ent = DataBlob(len(_ENTROPY), ctypes.cast(buf_ent, ctypes.POINTER(ctypes.c_char)))
    blob_out = DataBlob()
    CRYPTPROTECT_UI_FORBIDDEN = 0x1
    if not fn(ctypes.byref(blob_in), None, ctypes.byref(blob_ent), None, None,
              CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(blob_out)):
        raise OSError(ctypes.get_last_error(), f"{fn_name} başarısız")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(blob_out.pbData, ctypes.c_void_p))


def protect(text: str) -> str:
    """Diske yazılacak biçim. Boş değer boş kalır; Windows dışında düz metin."""
    if not text or not available():
        return text
    try:
        return PREFIX + base64.b64encode(_call("CryptProtectData", text.encode("utf-8"))).decode("ascii")
    except OSError:
        log.warning("Gizli değer şifrelenemedi; düz metin yazılıyor", exc_info=True)
        return text


def unprotect(stored: str) -> str:
    """Diskteki değeri çöz. Çözülemezse (başka kullanıcı/bilgisayar) boş döner."""
    if not stored.startswith(PREFIX):
        return stored  # eski sürümden düz metin
    if not available():
        return ""
    try:
        raw = base64.b64decode(stored[len(PREFIX):], validate=True)
        return _call("CryptUnprotectData", raw).decode("utf-8")
    except (OSError, ValueError):
        log.warning("Gizli ayar çözülemedi (başka kullanıcı ya da bilgisayar?); yeniden girilmeli")
        return ""
