"""Tıklanan öğenin adı ve türü (Windows erişilebilirlik arayüzü, MSAA; bağımlılıksız ctypes).

Rehberde "Tıkla" yerine "“Kaydet” düğmesine tıkla" yazabilmek için. Yalnız öğenin görünen adı
(accName) okunur; metin kutularının içeriği (accValue) hiçbir zaman okunmaz.
"""

from __future__ import annotations

import ctypes
import logging
import sys
from dataclasses import dataclass

log = logging.getLogger(__name__)

MAX_NAME = 60

# MSAA rol kodu → kısa ad (rehber metni steps/guide tarafında)
ROLES = {
    0x0C: "menuitem", 0x0B: "menu", 0x1E: "link", 0x22: "listitem", 0x24: "treeitem",
    0x25: "tab", 0x2A: "textbox", 0x2B: "button", 0x2C: "checkbox", 0x2D: "radio",
    0x2E: "combobox", 0x38: "button", 0x39: "button", 0x3E: "button", 0x3B: "button",
    0x1D: "cell", 0x33: "slider", 0x2F: "dropdown",
}


@dataclass(frozen=True)
class Element:
    name: str
    role: str  # ROLES değerlerinden biri ya da ""


def clean_name(name: str | None) -> str:
    """Tek satır, kısaltılmış ad; boş ya da çok uzun (belge gövdesi gibi) adlar atılır."""
    if not name:
        return ""
    text = " ".join(name.split())
    if len(text) > MAX_NAME * 2:
        return ""  # büyük olasılıkla bir metin alanının tamamı: adım için anlamsız
    return text if len(text) <= MAX_NAME else text[: MAX_NAME - 1] + "…"


def pick(name: str | None, role_code: int | None) -> Element | None:
    """Ham MSAA verisinden rehbere girecek öğe; işe yaramazsa None."""
    text = clean_name(name)
    if not text:
        return None
    role = ROLES.get(role_code or 0, "")
    if not role and len(text) > 40:
        return None  # türü bilinmeyen uzun adlar (pencere, bölme) gürültü
    return Element(text, role)


if sys.platform == "win32":
    from ctypes import wintypes

    class _VARIANT(ctypes.Structure):
        _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort), ("r2", ctypes.c_ushort),
                    ("r3", ctypes.c_ushort), ("val", ctypes.c_longlong), ("val2", ctypes.c_longlong)]

    _oleacc = ctypes.WinDLL("oleacc")
    _ole32 = ctypes.WinDLL("ole32")
    _oleaut32 = ctypes.WinDLL("oleaut32")
    _oleacc.AccessibleObjectFromPoint.argtypes = [wintypes.POINT, ctypes.POINTER(ctypes.c_void_p),
                                                  ctypes.POINTER(_VARIANT)]
    _oleacc.AccessibleObjectFromPoint.restype = ctypes.HRESULT
    _oleaut32.SysFreeString.argtypes = [ctypes.c_void_p]
    _oleaut32.VariantClear.argtypes = [ctypes.POINTER(_VARIANT)]

    def _method(obj: ctypes.c_void_p, index: int, *argtypes):
        vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        proto = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *argtypes)
        return lambda *args: proto(vtbl[index])(obj, *args)

    def com_init() -> bool:
        return _ole32.CoInitializeEx(None, 0x2) >= 0  # COINIT_APARTMENTTHREADED

    def com_uninit() -> None:
        _ole32.CoUninitialize()

    def element_at(x: int, y: int) -> Element | None:
        """Ekranın (fiziksel piksel) o noktasındaki öğe. COM bu iş parçacığında açık olmalı."""
        acc = ctypes.c_void_p()
        child = _VARIANT()
        try:
            hr = _oleacc.AccessibleObjectFromPoint(wintypes.POINT(x, y), ctypes.byref(acc), ctypes.byref(child))
        except OSError:
            return None
        if hr < 0 or not acc:
            return None
        try:
            # IDispatch'ten sonra IAccessible: 10 get_accName, 13 get_accRole
            bstr = ctypes.c_void_p()
            name = None
            if _method(acc, 10, _VARIANT, ctypes.POINTER(ctypes.c_void_p))(child, ctypes.byref(bstr)) >= 0 and bstr:
                name = ctypes.wstring_at(bstr.value)
                _oleaut32.SysFreeString(bstr)
            role = _VARIANT()
            code = None
            if _method(acc, 13, _VARIANT, ctypes.POINTER(_VARIANT))(child, ctypes.byref(role)) >= 0:
                if role.vt == 3:  # VT_I4
                    code = ctypes.c_int32(role.val & 0xFFFFFFFF).value
                _oleaut32.VariantClear(ctypes.byref(role))
            return pick(name, code)
        except OSError:
            log.debug("Erişilebilirlik sorgusu başarısız", exc_info=True)
            return None
        finally:
            _method(acc, 2)()  # Release
            _oleaut32.VariantClear(ctypes.byref(child))

else:  # pragma: no cover - yalnız Windows
    def com_init() -> bool:
        return False

    def com_uninit() -> None:
        pass

    def element_at(x: int, y: int) -> Element | None:
        return None
