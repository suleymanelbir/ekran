"""Webhook paylaşımı: videoyu multipart/form-data ile bir adrese POST eder (ör. n8n Webhook düğümü).

Gönderilen alanlar:
    data        video dosyasının kendisi (n8n'de ikili veri "data" adıyla gelir)
    event       "recording"
    filename    dosya adı
    size        bayt
    duration    saniye (biliniyorsa)
    created_at  kaydın bittiği an (ISO 8601, yerel saat dilimiyle)
    app         "ekran <sürüm>"

Dosya belleğe okunmaz; parça parça gönderilir (Content-Length ile, chunked değil;
bazı ters vekiller chunked yüklemeyi reddediyor).

Yanıt JSON'sa ve içinde "url" / "link" / "shareUrl" varsa bu bağlantı kullanıcıya gösterilir;
böylece n8n akışı videoyu bir yere yükleyip bağlantısını geri döndürebilir.
"""

from __future__ import annotations

import http.client
import json
import logging
import mimetypes
import secrets
import ssl
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from ekran import __version__
from ekran.i18n import t

log = logging.getLogger(__name__)

CHUNK = 256 * 1024
TIMEOUT = 60          # sn; bağlantı ve her okuma/yazma için
LINK_KEYS = ("url", "link", "shareUrl", "share_url")
FILE_FIELD = "data"


class ShareError(RuntimeError):
    pass


@dataclass
class ShareResult:
    status: int
    body: str
    link: str | None = None


def check_url(url: str) -> str:
    """Adresi doğrula; geçersizse ShareError. Boşlukları kırpılmış adresi döndürür."""
    url = url.strip()
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ShareError(t("Webhook adresi http:// ya da https:// ile başlamalı (ör. https://n8n.ornek.com/webhook/...).",
                           "Webhook URL must start with http:// or https:// (e.g. https://n8n.example.com/webhook/...)."))
    return url


def auth_header(token: str) -> str | None:
    """Belirteç → Authorization değeri. Zaten şema içeriyorsa ("Bearer x", "Basic y") olduğu gibi."""
    token = token.strip()
    if not token:
        return None
    if " " in token:
        return token
    return f"Bearer {token}"


class _MultipartBody:
    """Önsöz + dosya + kapanış; http.client bunu read() ile parça parça okur."""

    def __init__(self, fields: dict[str, str], path: Path,
                 progress: Callable[[int, int], None] | None = None):
        self.boundary = "ekran-" + secrets.token_hex(12)
        b = self.boundary
        head = []
        for name, value in fields.items():
            head.append(
                f'--{b}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'
            )
        ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        # RFC 7578: dosya adında ASCII dışı karakter olabilir; UTF-8 ile gönder
        fname = path.name.replace('"', "_")
        head.append(
            f'--{b}\r\nContent-Disposition: form-data; name="{FILE_FIELD}"; filename="{fname}"\r\n'
            f"Content-Type: {ctype}\r\n\r\n"
        )
        self._head = "".join(head).encode("utf-8")
        self._tail = f"\r\n--{b}--\r\n".encode()
        self._path = path
        self._file_size = path.stat().st_size
        self.length = len(self._head) + self._file_size + len(self._tail)
        self._progress = progress
        self._sent = 0

    @property
    def content_type(self) -> str:
        return f"multipart/form-data; boundary={self.boundary}"

    def __iter__(self):
        yield self._chunk(self._head)
        with self._path.open("rb") as f:
            while block := f.read(CHUNK):
                yield self._chunk(block)
        yield self._chunk(self._tail)

    def _chunk(self, data: bytes) -> bytes:
        self._sent += len(data)
        if self._progress:
            self._progress(self._sent, self.length)
        return data


def _connection(url: str, timeout: float) -> tuple[http.client.HTTPConnection, str]:
    parts = urlsplit(url)
    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    if parts.scheme == "https":
        conn = http.client.HTTPSConnection(
            parts.hostname, parts.port, timeout=timeout, context=ssl.create_default_context()
        )
    else:
        conn = http.client.HTTPConnection(parts.hostname, parts.port, timeout=timeout)
    return conn, path


def _finish(conn: http.client.HTTPConnection) -> ShareResult:
    resp = conn.getresponse()
    body = resp.read(64 * 1024).decode("utf-8", "replace")
    conn.close()
    result = ShareResult(resp.status, body, find_link(body))
    if not 200 <= resp.status < 300:
        detail = body.strip()[:200]
        hint = ""
        if resp.status == 404:
            hint = t(" n8n'de test adresi (/webhook-test/) yalnız 'Listen for test event' açıkken"
                     " çalışır; kalıcı kullanım için akışı etkinleştirip /webhook/ adresini kullan.",
                     " In n8n the test URL (/webhook-test/) only works while 'Listen for test event'"
                     " is on; for permanent use, activate the workflow and use the /webhook/ URL.")
        elif resp.status in (401, 403):
            hint = t(" Belirteç (Authorization) yanlış ya da eksik olabilir.",
                     " The token (Authorization) may be wrong or missing.")
        raise ShareError(t(f"Sunucu {resp.status} {resp.reason} döndü.{hint}",
                           f"Server returned {resp.status} {resp.reason}.{hint}")
                         + (f"\n{detail}" if detail else ""))
    return result


def find_link(body: str) -> str | None:
    """JSON yanıtta paylaşım bağlantısını bul (üst düzeyde ya da n8n'in tek öğeli listesinde)."""
    try:
        data = json.loads(body)
    except ValueError:
        return None
    if isinstance(data, list) and len(data) == 1:
        data = data[0]
    if not isinstance(data, dict):
        return None
    for key in LINK_KEYS:
        value = data.get(key)
        if isinstance(value, str) and value.startswith(("http://", "https://")):
            return value
    return None


def _request(url: str, token: str, body, headers: dict[str, str], timeout: float) -> ShareResult:
    url = check_url(url)
    conn, path = _connection(url, timeout)
    headers = {"User-Agent": f"ekran/{__version__}", **headers}
    if auth := auth_header(token):
        headers["Authorization"] = auth
    try:
        conn.request("POST", path, body=body, headers=headers)
        return _finish(conn)
    except ShareError:
        raise
    except ssl.SSLError as e:
        raise ShareError(t(f"TLS hatası: {e.reason or e}", f"TLS error: {e.reason or e}")) from e
    except TimeoutError as e:
        raise ShareError(t("Sunucu zamanında yanıt vermedi.", "The server did not respond in time.")) from e
    except OSError as e:
        raise ShareError(t(f"Bağlanılamadı: {e.strerror or e}", f"Could not connect: {e.strerror or e}")) from e
    except http.client.HTTPException as e:
        raise ShareError(t(f"Geçersiz HTTP yanıtı: {e}", f"Invalid HTTP response: {e}")) from e
    finally:
        conn.close()


def send_video(
    url: str,
    path: Path,
    token: str = "",
    duration: float | None = None,
    progress: Callable[[int, int], None] | None = None,
    timeout: float = TIMEOUT,
) -> ShareResult:
    """Videoyu webhook'a gönder. Başarısızsa ShareError."""
    path = Path(path)
    if not path.is_file():
        raise ShareError(t(f"Dosya bulunamadı: {path}", f"File not found: {path}"))
    fields = {
        "event": "recording",
        "filename": path.name,
        "size": str(path.stat().st_size),
        "created_at": datetime.fromtimestamp(path.stat().st_mtime).astimezone().isoformat(timespec="seconds"),
        "app": f"ekran {__version__}",
    }
    if duration:
        fields["duration"] = f"{duration:.2f}"
    body = _MultipartBody(fields, path, progress)
    log.info("Webhook'a gönderiliyor: %s (%d bayt)", path.name, body.length)
    result = _request(url, token, body, {
        "Content-Type": body.content_type,
        "Content-Length": str(body.length),
    }, timeout)
    log.info("Webhook yanıtı %s%s", result.status, f", bağlantı: {result.link}" if result.link else "")
    return result


def send_test(url: str, token: str = "", timeout: float = 15) -> ShareResult:
    """Ayarlar penceresindeki 'Dene' düğmesi: küçük bir JSON gönderir."""
    payload = json.dumps({
        "event": "test",
        "app": f"ekran {__version__}",
        "message": "ekran bağlantı denemesi",
    }).encode()
    return _request(url, token, payload, {
        "Content-Type": "application/json",
        "Content-Length": str(len(payload)),
    }, timeout)
