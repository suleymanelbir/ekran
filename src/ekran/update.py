"""Yeni sürüm denetimi: GitHub'daki son sürümün numarasını sorar.

Gönderilen tek şey sıradan bir HTTPS isteğidir (User-Agent: ekran/<sürüm>); kullanıcıya ait
hiçbir bilgi gönderilmez. Ayarlar → Genel'den kapatılabilir. Uygulama kendini güncellemez:
yeni sürüm varsa bildirir, indirme sayfası tarayıcıda açılır.
"""

from __future__ import annotations

import json
import logging
import re
import time
import urllib.request
from dataclasses import dataclass

from ekran import __version__
from ekran.i18n import t

log = logging.getLogger(__name__)

REPO = "suleymanelbir/ekran"
API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES_URL = f"https://github.com/{REPO}/releases/latest"
CHECK_INTERVAL = 24 * 3600  # saniye: kendiliğinden denetim en fazla günde bir

_VERSION_RE = re.compile(r"^\s*v?(\d+(?:\.\d+){0,3})")


class UpdateError(Exception):
    pass


@dataclass(frozen=True)
class Release:
    version: str  # "0.5.0" (baştaki v'siz)
    url: str      # sürüm sayfası


def parse_version(text: str) -> tuple[int, ...] | None:
    """'v0.4.0', '0.4', '1.2.3-beta' → (0, 4, 0) …; sayı yoksa None."""
    m = _VERSION_RE.match(text or "")
    if not m:
        return None
    parts = [int(p) for p in m.group(1).split(".")]
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def is_newer(latest: str, current: str = __version__) -> bool:
    a, b = parse_version(latest), parse_version(current)
    return a is not None and b is not None and a > b


def due(last_check: str, now: float | None = None, interval: float = CHECK_INTERVAL) -> bool:
    """Son denetimden bu yana `interval` geçti mi? (last_check: Unix zamanı, metin)"""
    try:
        last = float(last_check)
    except (TypeError, ValueError):
        return True
    now = time.time() if now is None else now
    return not 0 <= now - last < interval


def parse_release(data: object) -> Release:
    if not isinstance(data, dict):
        raise UpdateError(t("Beklenmeyen yanıt.", "Unexpected response."))
    tag = str(data.get("tag_name") or "")
    ver = parse_version(tag)
    if ver is None:
        raise UpdateError(t(f"Sürüm numarası okunamadı: {tag!r}", f"Could not read the version number: {tag!r}"))
    url = str(data.get("html_url") or RELEASES_URL)
    if not url.startswith("https://github.com/"):
        url = RELEASES_URL  # yalnız GitHub sayfası açılır
    return Release(".".join(str(p) for p in ver), url)


def fetch_latest(timeout: float = 10, url: str = API_URL) -> Release:
    req = urllib.request.Request(url, headers={
        "User-Agent": f"ekran/{__version__}",
        "Accept": "application/vnd.github+json",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read(256 * 1024).decode("utf-8"))
    except (OSError, ValueError) as e:
        raise UpdateError(t(f"GitHub'a ulaşılamadı: {e}", f"Could not reach GitHub: {e}")) from e
    rel = parse_release(data)
    log.info("Son sürüm: %s (kurulu %s)", rel.version, __version__)
    return rel
