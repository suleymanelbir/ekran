"""SFTP/SCP ile sunucuya yükleme: Windows 10/11'le gelen OpenSSH `scp.exe` kullanılır.

Yalnız anahtarla kimlik doğrulama (BatchMode): ekran parola sormaz ve saklamaz. Anahtar dosyası
verilmezse ssh-agent ya da varsayılan anahtarlar (~/.ssh/id_ed25519, id_rsa…) denenir.
Sunucu anahtarı ilk bağlantıda kaydedilir (accept-new), sonra değişirse bağlantı reddedilir.
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from ekran.share.webhook import ShareError, ShareResult

log = logging.getLogger(__name__)

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


@dataclass(frozen=True)
class SftpConfig:
    host: str
    user: str
    port: int = 22
    remote_dir: str = ""     # ör. /var/www/videolar (boş: kullanıcının ev klasörü)
    key_file: str = ""       # özel anahtar; boşsa ssh-agent / varsayılan anahtarlar
    public_url: str = ""     # ör. https://ornek.com/videolar → bağlantı

    def check(self) -> None:
        if not self.host.strip() or any(c in self.host for c in " /@:"):
            raise ShareError("SFTP sunucu adı geçersiz (ör. sunucu.ornek.com).")
        if not self.user.strip() or any(c in self.user for c in " @:/"):
            raise ShareError("SFTP kullanıcı adı geçersiz.")
        if not 0 < int(self.port) < 65536:
            raise ShareError("SFTP bağlantı noktası 1-65535 arasında olmalı.")
        if any(c in self.remote_dir for c in "'\"`$;|&\n"):
            raise ShareError("Uzak klasör adında tırnak ve kabuk karakterleri olamaz.")
        if self.key_file.strip() and not Path(self.key_file.strip()).is_file():
            raise ShareError(f"Anahtar dosyası bulunamadı: {self.key_file}")


def find_scp() -> Path:
    system = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "OpenSSH" / "scp.exe"
    if system.is_file():
        return system
    if found := shutil.which("scp"):
        return Path(found)
    raise ShareError(
        "scp bulunamadı. Windows'ta Ayarlar → Uygulamalar → İsteğe bağlı özellikler → "
        "'OpenSSH İstemcisi'ni ekle."
    )


def remote_target(cfg: SftpConfig, filename: str) -> str:
    folder = cfg.remote_dir.strip().rstrip("/")
    path = f"{folder}/{filename}" if folder else filename
    return f"{cfg.user.strip()}@{cfg.host.strip()}:{path}"


def build_command(cfg: SftpConfig, path: Path, scp: Path | None = None) -> list[str]:
    cmd = [
        str(scp or find_scp()), "-B", "-q",
        "-P", str(int(cfg.port)),
        "-o", "BatchMode=yes",
        "-o", "ConnectTimeout=15",
        "-o", "StrictHostKeyChecking=accept-new",
    ]
    if cfg.key_file.strip():
        cmd += ["-i", cfg.key_file.strip(), "-o", "IdentitiesOnly=yes"]
    cmd += [str(path), remote_target(cfg, path.name)]
    return cmd


def explain(stderr: str) -> str:
    """scp hata çıktısına Türkçe ipucu ekle."""
    text = stderr.strip().splitlines()[-1] if stderr.strip() else "bilinmeyen hata"
    low = stderr.lower()
    if "permission denied" in low and "publickey" in low:
        return (f"{text} - Anahtar kabul edilmedi. Sunucuda ~/.ssh/authorized_keys'e açık anahtarın "
                "eklenmeli; parola ile giriş desteklenmiyor.")
    if "host key verification failed" in low or "remote host identification has changed" in low:
        return f"{text} - Sunucu anahtarı değişmiş; doğruysa known_hosts'tan eski kaydı sil."
    if "could not resolve hostname" in low:
        return f"{text} - Sunucu adı çözülemedi."
    if "connection refused" in low or "timed out" in low:
        return f"{text} - Sunucuya ulaşılamadı (adres ya da bağlantı noktası?)."
    if "no such file or directory" in low:
        return f"{text} - Uzak klasör yok."
    return text


def upload(
    cfg: SftpConfig,
    path: Path,
    progress: Callable[[int, int], None] | None = None,
    scp: Path | None = None,
) -> ShareResult:
    cfg.check()
    path = Path(path)
    if not path.is_file():
        raise ShareError(f"Dosya bulunamadı: {path}")
    size = path.stat().st_size
    cmd = build_command(cfg, path, scp)
    log.info("SFTP: %s", subprocess.list2cmdline(cmd))
    if progress:
        progress(0, size)
    # yavaş bağlantıda da yetişsin: en az 2 dk, ~100 KB/sn varsayımıyla
    timeout = max(120, size / 100_000)
    try:
        out = subprocess.run(
            cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
            stdin=subprocess.DEVNULL, timeout=timeout, creationflags=_NO_WINDOW, check=False,
        )
    except subprocess.TimeoutExpired as e:
        raise ShareError("Yükleme zaman aşımına uğradı.") from e
    except OSError as e:
        raise ShareError(f"scp çalıştırılamadı: {e}") from e
    if out.returncode != 0:
        raise ShareError(explain(out.stderr))
    if progress:
        progress(size, size)
    link = None
    if cfg.public_url.strip():
        link = cfg.public_url.strip().rstrip("/") + "/" + quote(path.name)
    log.info("SFTP yüklemesi tamam: %s", remote_target(cfg, path.name))
    return ShareResult(0, out.stderr, link)


def find_sftp() -> Path:
    return find_scp().with_name("sftp.exe" if os.name == "nt" else "sftp")


def check_login(cfg: SftpConfig, sftp: Path | None = None) -> ShareResult:
    """Bağlantı denemesi: giriş yap, uzak klasöre geç, çık (hiçbir şey yazmaz)."""
    cfg.check()
    exe = sftp or find_sftp()
    cmd = [str(exe), "-b", "-", "-P", str(int(cfg.port)), "-o", "BatchMode=yes",
           "-o", "ConnectTimeout=15", "-o", "StrictHostKeyChecking=accept-new"]
    if cfg.key_file.strip():
        cmd += ["-i", cfg.key_file.strip(), "-o", "IdentitiesOnly=yes"]
    cmd.append(f"{cfg.user.strip()}@{cfg.host.strip()}")
    script = (f'cd "{cfg.remote_dir.strip()}"\n' if cfg.remote_dir.strip() else "") + "pwd\nbye\n"
    try:
        out = subprocess.run(cmd, input=script, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=40, creationflags=_NO_WINDOW, check=False)
    except subprocess.TimeoutExpired as e:
        raise ShareError("Sunucu zamanında yanıt vermedi.") from e
    except OSError as e:
        raise ShareError(f"sftp çalıştırılamadı: {e}") from e
    if out.returncode != 0:
        raise ShareError(explain(out.stderr))
    return ShareResult(0, out.stdout)
