"""S3 uyumlu depolamaya (MinIO, AWS S3, Cloudflare R2, Backblaze B2…) yükleme.

Bağımlılıksız: AWS Signature V4 standart kütüphaneyle imzalanır. Dosya tek PUT ile, akışla
gönderilir (gövde imzalanmaz: UNSIGNED-PAYLOAD; bu yüzden https önerilir). Adresleme
"path-style"dır (https://uç-nokta/kova/anahtar): MinIO'nun varsayılanı, AWS de destekler.

Bağlantı: `public_url` verilmişse <public_url>/<anahtar>, yoksa 7 gün geçerli imzalı GET adresi.
"""

from __future__ import annotations

import hashlib
import hmac
import http.client
import logging
import ssl
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote, urlsplit

from ekran.i18n import t
from ekran.share.webhook import ShareError, ShareResult

log = logging.getLogger(__name__)

CHUNK = 256 * 1024
PRESIGN_SECONDS = 7 * 24 * 3600  # SigV4'ün izin verdiği en uzun süre
UNSIGNED = "UNSIGNED-PAYLOAD"


@dataclass(frozen=True)
class S3Config:
    endpoint: str          # https://minio.ornek.com:9000
    bucket: str
    access_key: str
    secret_key: str
    region: str = "us-east-1"
    prefix: str = ""       # ör. "ekran/" → ekran/<dosya>
    public_url: str = ""   # ör. https://cdn.ornek.com/videolar

    def check(self) -> None:
        parts = urlsplit(self.endpoint.strip())
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise ShareError(t("S3 uç noktası http:// ya da https:// ile başlamalı (ör. https://minio.ornek.com).",
                               "S3 endpoint must start with http:// or https:// (e.g. https://minio.example.com)."))
        if not self.bucket.strip():
            raise ShareError(t("S3 kova (bucket) adı boş.", "S3 bucket name is empty."))
        if not self.access_key.strip() or not self.secret_key.strip():
            raise ShareError(t("S3 erişim anahtarı ve gizli anahtar gerekli.", "S3 access key and secret key are required."))


def _enc(s: str, safe: str = "-_.~") -> str:
    return quote(s, safe=safe)


def _hmac(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode(), hashlib.sha256).digest()


def signing_key(secret: str, date: str, region: str, service: str = "s3") -> bytes:
    k = _hmac(("AWS4" + secret).encode(), date)
    k = _hmac(k, region)
    k = _hmac(k, service)
    return _hmac(k, "aws4_request")


def _sign(secret: str, amz_date: str, region: str, canonical: str) -> str:
    date = amz_date[:8]
    scope = f"{date}/{region}/s3/aws4_request"
    to_sign = "\n".join([
        "AWS4-HMAC-SHA256", amz_date, scope, hashlib.sha256(canonical.encode()).hexdigest()
    ])
    return hmac.new(signing_key(secret, date, region), to_sign.encode(), hashlib.sha256).hexdigest()


def object_path(bucket: str, key: str) -> str:
    """Path-style nesne yolu, segmentleri kodlanmış."""
    return "/" + _enc(bucket) + "/" + "/".join(_enc(p) for p in key.split("/"))


def presign_get(
    host: str, path: str, access_key: str, secret_key: str, region: str,
    amz_date: str, expires: int = PRESIGN_SECONDS,
) -> str:
    """İmzalı GET sorgu dizesi (?X-Amz-...). `path` kodlanmış olmalı."""
    scope = f"{amz_date[:8]}/{region}/s3/aws4_request"
    params = {
        "X-Amz-Algorithm": "AWS4-HMAC-SHA256",
        "X-Amz-Credential": f"{access_key}/{scope}",
        "X-Amz-Date": amz_date,
        "X-Amz-Expires": str(expires),
        "X-Amz-SignedHeaders": "host",
    }
    query = "&".join(f"{_enc(k)}={_enc(v)}" for k, v in sorted(params.items()))
    canonical = "\n".join(["GET", path, query, f"host:{host}", "", "host", UNSIGNED])
    sig = _sign(secret_key, amz_date, region, canonical)
    return f"{query}&X-Amz-Signature={sig}"


def _host_header(endpoint: str) -> tuple[str, str, int | None, str]:
    parts = urlsplit(endpoint.strip())
    default = 443 if parts.scheme == "https" else 80
    host = parts.hostname or ""
    if parts.port and parts.port != default:
        host = f"{host}:{parts.port}"
    return parts.scheme, host, parts.port, parts.path.rstrip("/")


def object_key(cfg: S3Config, filename: str) -> str:
    prefix = cfg.prefix.strip().strip("/")
    return f"{prefix}/{filename}" if prefix else filename


def upload(
    cfg: S3Config,
    path: Path,
    progress: Callable[[int, int], None] | None = None,
    timeout: float = 60,
    now: datetime | None = None,
) -> ShareResult:
    cfg.check()
    path = Path(path)
    if not path.is_file():
        raise ShareError(t(f"Dosya bulunamadı: {path}", f"File not found: {path}"))
    scheme, host, port, base = _host_header(cfg.endpoint)
    key = object_key(cfg, path.name)
    obj = base + object_path(cfg.bucket.strip(), key)
    amz_date = (now or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")
    size = path.stat().st_size
    ctype = "video/mp4" if path.suffix.lower() == ".mp4" else (
        "image/gif" if path.suffix.lower() == ".gif" else "application/octet-stream")
    headers = {
        "content-type": ctype,
        "host": host,
        "x-amz-content-sha256": UNSIGNED,
        "x-amz-date": amz_date,
    }
    signed = ";".join(sorted(headers))
    canonical = "\n".join([
        "PUT", obj, "",
        *(f"{k}:{headers[k]}" for k in sorted(headers)), "",
        signed, UNSIGNED,
    ])
    sig = _sign(cfg.secret_key.strip(), amz_date, cfg.region.strip() or "us-east-1", canonical)
    scope = f"{amz_date[:8]}/{cfg.region.strip() or 'us-east-1'}/s3/aws4_request"
    auth = (f"AWS4-HMAC-SHA256 Credential={cfg.access_key.strip()}/{scope}, "
            f"SignedHeaders={signed}, Signature={sig}")

    def body():
        sent = 0
        with path.open("rb") as f:
            while block := f.read(CHUNK):
                sent += len(block)
                if progress:
                    progress(sent, size)
                yield block

    hostname = urlsplit(cfg.endpoint.strip()).hostname
    conn = (http.client.HTTPSConnection(hostname, port, timeout=timeout, context=ssl.create_default_context())
            if scheme == "https" else http.client.HTTPConnection(hostname, port, timeout=timeout))
    send_headers = {
        "Content-Type": ctype, "x-amz-content-sha256": UNSIGNED, "x-amz-date": amz_date,
        "Authorization": auth, "Content-Length": str(size),
    }
    log.info("S3'e yükleniyor: %s%s (%d bayt)", host, obj, size)
    try:
        conn.request("PUT", obj, body=body(), headers=send_headers)
        resp = conn.getresponse()
        text = resp.read(16 * 1024).decode("utf-8", "replace")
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
    if not 200 <= resp.status < 300:
        code = _xml_tag(text, "Code")
        msg = _xml_tag(text, "Message")
        hint = {
            "NoSuchBucket": t(" Kova yok; önce MinIO'da oluştur.", " Bucket doesn't exist; create it in MinIO first."),
            "SignatureDoesNotMatch": t(" Gizli anahtar ya da bölge (region) yanlış olabilir.",
                                      " The secret key or region may be wrong."),
            "InvalidAccessKeyId": t(" Erişim anahtarı tanınmadı.", " Access key not recognized."),
            "AccessDenied": t(" Bu anahtarın kovaya yazma izni yok.", " This key has no write permission on the bucket."),
        }.get(code or "", "")
        raise ShareError(f"S3 {resp.status}: {code or resp.reason}" + (f" - {msg}" if msg else "") + hint)

    if cfg.public_url.strip():
        link = cfg.public_url.strip().rstrip("/") + "/" + "/".join(_enc(p) for p in key.split("/"))
    else:
        query = presign_get(host, obj, cfg.access_key.strip(), cfg.secret_key.strip(),
                            cfg.region.strip() or "us-east-1", amz_date)
        link = f"{scheme}://{host}{obj}?{query}"
    log.info("S3 yüklemesi tamam (%s)", resp.status)
    return ShareResult(resp.status, text, link)


def _xml_tag(text: str, tag: str) -> str | None:
    a, b = text.find(f"<{tag}>"), text.find(f"</{tag}>")
    if a == -1 or b == -1:
        return None
    return text[a + len(tag) + 2:b].strip() or None


def check_bucket(cfg: S3Config, timeout: float = 15, now: datetime | None = None) -> ShareResult:
    """Bağlantı denemesi: kovaya imzalı HEAD isteği (hiçbir şey yazmaz)."""
    cfg.check()
    scheme, host, port, base = _host_header(cfg.endpoint)
    path = base + "/" + _enc(cfg.bucket.strip())
    amz_date = (now or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")
    region = cfg.region.strip() or "us-east-1"
    headers = {"host": host, "x-amz-content-sha256": UNSIGNED, "x-amz-date": amz_date}
    signed = ";".join(sorted(headers))
    canonical = "\n".join(["HEAD", path, "", *(f"{k}:{headers[k]}" for k in sorted(headers)), "",
                           signed, UNSIGNED])
    sig = _sign(cfg.secret_key.strip(), amz_date, region, canonical)
    auth = (f"AWS4-HMAC-SHA256 Credential={cfg.access_key.strip()}/{amz_date[:8]}/{region}/s3/aws4_request, "
            f"SignedHeaders={signed}, Signature={sig}")
    hostname = urlsplit(cfg.endpoint.strip()).hostname
    conn = (http.client.HTTPSConnection(hostname, port, timeout=timeout, context=ssl.create_default_context())
            if scheme == "https" else http.client.HTTPConnection(hostname, port, timeout=timeout))
    try:
        conn.request("HEAD", path, headers={
            "x-amz-content-sha256": UNSIGNED, "x-amz-date": amz_date, "Authorization": auth})
        resp = conn.getresponse()
        resp.read()
    except OSError as e:
        raise ShareError(t(f"Bağlanılamadı: {getattr(e, 'strerror', None) or e}",
                           f"Could not connect: {getattr(e, 'strerror', None) or e}")) from e
    except http.client.HTTPException as e:
        raise ShareError(t(f"Geçersiz HTTP yanıtı: {e}", f"Invalid HTTP response: {e}")) from e
    finally:
        conn.close()
    if resp.status == 404:
        raise ShareError(t("Kova bulunamadı; önce oluştur.", "Bucket not found; create it first."))
    if resp.status in (401, 403):
        raise ShareError(t(f"Erişim reddedildi ({resp.status}): anahtarlar, bölge ya da izinler yanlış.",
                           f"Access denied ({resp.status}): keys, region or permissions are wrong."))
    if not 200 <= resp.status < 300:
        raise ShareError(f"S3 {resp.status} {resp.reason}")
    return ShareResult(resp.status, "")
