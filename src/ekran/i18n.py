"""Arayüz dili: Türkçe ve İngilizce.

Her kullanıcı metni iki dilde, kullanıldığı yerde yazılır:

    from ekran.i18n import t
    label = t("Kaydı durdur", "Stop recording")
    text = t(f"{n} parça birleştirildi", f"{n} parts joined")

Ayrı bir çeviri dosyası yok: metin ile karşılığı yan yana durur, biri değişince öbürü unutulmaz.
Günlük (log) satırları çevrilmez.

Dil sırası: EKRAN_LANG ortam değişkeni → ayarlar.json'daki `language` → Windows arayüz dili
(Türkçe değilse İngilizce). Dil ilk `t()` çağrısında belirlenir; değişiklik yeniden başlatınca geçerli olur.
"""

from __future__ import annotations

import locale
import os
import sys

LANGUAGES = ("tr", "en")
LANGUAGE_CHOICES = ("auto", "tr", "en")  # ayarlarda seçilebilenler

_lang: str | None = None


def system_language() -> str:
    """İşletim sisteminin arayüz dili: Türkçe ise "tr", değilse "en"."""
    code = ""
    if sys.platform == "win32":
        try:
            import ctypes

            lcid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            code = "tr" if lcid & 0x3FF == 0x1F else "en"  # LANG_TURKISH = 0x1F
        except (OSError, AttributeError):
            code = ""
    if not code:
        loc = (locale.getlocale()[0] or os.environ.get("LANG") or "").lower()
        code = "tr" if loc.startswith(("tr", "turkish")) else "en"
    return code


def resolve(setting: str | None = None) -> str:
    env = (os.environ.get("EKRAN_LANG") or "").strip().lower()
    if env in LANGUAGES:
        return env
    if setting in LANGUAGES:
        return setting
    return system_language()


def _from_settings() -> str | None:
    try:
        from ekran.config import Settings

        return Settings.load().language
    except (ImportError, AttributeError, OSError, ValueError):  # okunamazsa sistem diline düş
        return None


def language() -> str:
    global _lang
    if _lang is None:
        _lang = resolve(_from_settings())
    return _lang


def set_language(lang: str | None) -> str:
    """Dili zorla (testler, açılış). None: yeniden belirle."""
    global _lang
    _lang = lang if lang in LANGUAGES else None
    return language()


def t(tr: str, en: str) -> str:
    return en if language() == "en" else tr
