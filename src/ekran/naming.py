"""Kayıt dosyalarının adları: ad kalıbı, geçersiz karakter temizliği, yeniden adlandırma."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from ekran.i18n import t

DEFAULT_TEMPLATE = "ekran_{tarih}_{saat}"
PLACEHOLDERS = {"tarih": "%Y-%m-%d", "saat": "%H-%M-%S", "yil": "%Y", "ay": "%m", "gun": "%d"}
MAX_STEM = 150  # Windows yol sınırına (260) klasöre pay bırak

_INVALID = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
             *(f"LPT{i}" for i in range(1, 10))}


class RenameError(ValueError):
    """Kullanıcıya gösterilecek ad hatası."""


def clean_stem(text: str) -> str:
    """Kullanıcının yazdığı adı Windows'ta geçerli bir dosya adına (uzantısız) çevir."""
    s = _INVALID.sub("_", text.strip())
    s = re.sub(r"\s+", " ", s).strip(" .")  # Windows sondaki nokta ve boşluğu siler
    s = s[:MAX_STEM].rstrip(" .")
    if s.split(".")[0].upper() in _RESERVED:
        s = "_" + s
    return s


def check_template(template: str) -> str | None:
    """Kalıp hatalıysa açıklama, değilse None."""
    if not template.strip():
        return t("Dosya adı kalıbı boş olamaz.", "The file name template cannot be empty.")
    for name in re.findall(r"\{([^{}]*)\}", template):
        if name not in PLACEHOLDERS:
            return t(f"Bilinmeyen alan: {{{name}}}. Kullanılabilenler: ",
                     f"Unknown field: {{{name}}}. Available: ") + ", ".join(
                f"{{{k}}}" for k in PLACEHOLDERS)
    if template.count("{") != template.count("}"):
        return t("Kalıpta süslü parantezler eşleşmiyor.", "The braces in the template do not match.")
    if not clean_stem(render(template, datetime(2026, 1, 1))):
        return t("Kalıptan geçerli bir dosya adı çıkmıyor.", "The template does not produce a valid file name.")
    return None


def render(template: str, now: datetime | None = None) -> str:
    """Kalıbı doldur: {tarih} 2026-12-14, {saat} 10-30-05, {yil} {ay} {gun}."""
    now = now or datetime.now()

    def sub(m: re.Match) -> str:
        fmt = PLACEHOLDERS.get(m.group(1))
        return now.strftime(fmt) if fmt else m.group(0)

    return re.sub(r"\{([^{}]*)\}", sub, template)


def stem_for(template: str, now: datetime | None = None) -> str:
    """Kalıptan dosya adı (uzantısız); kalıp bozuksa varsayılan."""
    if check_template(template):
        template = DEFAULT_TEMPLATE
    return clean_stem(render(template, now)) or clean_stem(render(DEFAULT_TEMPLATE, now))


def unique(path: Path) -> Path:
    """Varsa ad_2, ad_3… dene; var olan dosyanın üstüne yazma."""
    if not path.exists():
        return path
    n = 2
    while True:
        cand = path.with_name(f"{path.stem}_{n}{path.suffix}")
        if not cand.exists():
            return cand
        n += 1


def rename_file(path: Path, new_name: str) -> Path:
    """Dosyayı aynı klasörde yeniden adlandır; uzantı korunur. Yeni yolu döndürür.

    Yazılan addaki uzantı (ör. "x.mp4") yok sayılır; aynı adda dosya varsa RenameError.
    """
    stem = new_name.strip()
    if stem.lower().endswith(path.suffix.lower()):
        stem = stem[: -len(path.suffix)]
    stem = clean_stem(stem)
    if not stem:
        raise RenameError(t("Geçerli bir ad yaz.", "Enter a valid name."))
    target = path.with_name(stem + path.suffix)
    if target.name == path.name:  # Path karşılaştırması Windows'ta harf büyüklüğüne bakmaz
        return path
    # Windows büyük/küçük harf duyarsız: yalnız harf büyüklüğü değişiyorsa aynı dosyadır
    same_file = target.name.lower() == path.name.lower()
    if target.exists() and not same_file:
        raise RenameError(t(f"Bu klasörde \"{target.name}\" zaten var.",
                                f"\"{target.name}\" already exists in this folder."))
    try:
        path.rename(target)
    except PermissionError as e:
        raise RenameError(t("Dosya kullanımda (bir programda açık olabilir); kapatıp yeniden dene.",
                                "The file is in use (it may be open in another program); close it and try again.")) from e
    except OSError as e:
        raise RenameError(t(f"Yeniden adlandırılamadı: {e.strerror or e}",
                                f"Could not rename: {e.strerror or e}")) from e
    return target
