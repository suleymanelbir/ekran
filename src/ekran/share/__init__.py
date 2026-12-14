"""Paylaşım hedefleri: webhook (n8n), MinIO/S3, SFTP. Varsayılan kapalı.

`upload` ayarlardaki hedefe göre doğru modülü çağırır; hepsi ShareResult döndürür
ya da ShareError fırlatır.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from ekran.config import Settings
from ekran.i18n import t
from ekran.share.webhook import ShareError, ShareResult

SHARE_TARGETS = {"webhook": "Webhook (n8n)", "s3": "MinIO / S3", "sftp": "SFTP (scp)"}

__all__ = ["SHARE_TARGETS", "ShareError", "ShareResult", "check", "ready", "upload"]


def s3_config(s: Settings):
    from ekran.share.s3 import S3Config

    return S3Config(s.s3_endpoint, s.s3_bucket, s.s3_access_key, s.s3_secret_key,
                    s.s3_region or "us-east-1", s.s3_prefix, s.s3_public_url)


def sftp_config(s: Settings):
    from ekran.share.sftp import SftpConfig

    try:
        port = int(s.sftp_port or 22)
    except ValueError:
        port = 0
    return SftpConfig(s.sftp_host, s.sftp_user, port, s.sftp_dir, s.sftp_key, s.sftp_public_url)


def ready(s: Settings) -> bool:
    """Paylaşım açık ve seçili hedefin zorunlu alanları dolu mu."""
    if not s.share_enabled:
        return False
    if s.share_target == "s3":
        return all(x.strip() for x in (s.s3_endpoint, s.s3_bucket, s.s3_access_key, s.s3_secret_key))
    if s.share_target == "sftp":
        return bool(s.sftp_host.strip() and s.sftp_user.strip())
    return bool(s.webhook_url.strip())


def validate(s: Settings) -> None:
    """Seçili hedefin ayarları geçerli mi; değilse ShareError."""
    from ekran.share.webhook import check_url

    if s.share_target == "s3":
        s3_config(s).check()
    elif s.share_target == "sftp":
        sftp_config(s).check()
    else:
        check_url(s.webhook_url)


def upload(s: Settings, path: Path, duration: float | None = None,
           progress: Callable[[int, int], None] | None = None) -> ShareResult:
    if s.share_target == "s3":
        from ekran.share import s3

        return s3.upload(s3_config(s), path, progress)
    if s.share_target == "sftp":
        from ekran.share import sftp

        return sftp.upload(sftp_config(s), path, progress)
    from ekran.share.webhook import send_video

    return send_video(s.webhook_url, path, s.webhook_token, duration, progress)


def check(s: Settings) -> str:
    """'Bağlantıyı dene': hiçbir dosya yazmadan bağlantıyı sına; kullanıcıya gösterilecek metin."""
    if s.share_target == "s3":
        from ekran.share import s3

        s3.check_bucket(s3_config(s))
        return t(f"Çalışıyor: '{s.s3_bucket}' kovasına erişildi.", f"Working: bucket '{s.s3_bucket}' is reachable.")
    if s.share_target == "sftp":
        from ekran.share import sftp

        sftp.check_login(sftp_config(s))
        return t("Çalışıyor: giriş yapıldı", "Working: logged in") + (
            t(", klasör var.", ", folder exists.") if s.sftp_dir.strip() else ".")
    from ekran.share.webhook import send_test

    r = send_test(s.webhook_url, s.webhook_token)
    return t(f"Çalışıyor: sunucu {r.status} döndü.", f"Working: server returned {r.status}.")
