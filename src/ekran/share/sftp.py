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

from ekran.i18n import t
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
            raise ShareError(t("SFTP sunucu adı geçersiz (ör. sunucu.ornek.com).", "Invalid SFTP host name (e.g. server.example.com)."))
        if not self.user.strip() or any(c in self.user for c in " @:/"):
            raise ShareError(t("SFTP kullanıcı adı geçersiz.", "Invalid SFTP user name."))
        if not 0 < int(self.port) < 65536:
            raise ShareError(t("SFTP bağlantı noktası 1-65535 arasında olmalı.", "SFTP port must be between 1 and 65535."))
        if any(c in self.remote_dir for c in "'\"`$;|&\n"):
            raise ShareError(t("Uzak klasör adında tırnak ve kabuk karakterleri olamaz.",
                               "Remote folder name can't contain quotes or shell characters."))
        if self.key_file.strip() and not Path(self.key_file.strip()).is_file():
            raise ShareError(t(f"Anahtar dosyası bulunamadı: {self.key_file}", f"Key file not found: {self.key_file}"))


def find_scp() -> Path:
    system = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "OpenSSH" / "scp.exe"
    if system.is_file():
        return system
    if found := shutil.which("scp"):
        return Path(found)
    raise ShareError(t(
        "scp bulunamadı. Windows'ta Ayarlar → Uygulamalar → İsteğe bağlı özellikler → "
        "'OpenSSH İstemcisi'ni ekle.",
        "scp not found. In Windows, add 'OpenSSH Client' under Settings → Apps → Optional features.",
    ))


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
    text = stderr.strip().splitlines()[-1] if stderr.strip() else t("bilinmeyen hata", "unknown error")
    low = stderr.lower()
    if "permission denied" in low and "publickey" in low:
        return t(f"{text} - Anahtar kabul edilmedi. Sunucuda ~/.ssh/authorized_keys'e açık anahtarın "
                 "eklenmeli; parola ile giriş desteklenmiyor.",
                 f"{text} - Key not accepted. Your public key must be in ~/.ssh/authorized_keys on the "
                 "server; password login is not supported.")
    if "host key verification failed" in low or "remote host identification has changed" in low:
        return t(f"{text} - Sunucu anahtarı değişmiş; doğruysa known_hosts'tan eski kaydı sil.",
                 f"{text} - The server key has changed; if that's expected, remove the old entry from known_hosts.")
    if "could not resolve hostname" in low:
        return t(f"{text} - Sunucu adı çözülemedi.", f"{text} - Could not resolve the host name.")
    if "connection refused" in low or "timed out" in low:
        return t(f"{text} - Sunucuya ulaşılamadı (adres ya da bağlantı noktası?).",
                 f"{text} - Could not reach the server (address or port?).")
    if "no such file or directory" in low:
        return t(f"{text} - Uzak klasör yok.", f"{text} - Remote folder doesn't exist.")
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
        raise ShareError(t(f"Dosya bulunamadı: {path}", f"File not found: {path}"))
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
        raise ShareError(t("Yükleme zaman aşımına uğradı.", "Upload timed out.")) from e
    except OSError as e:
        raise ShareError(t(f"scp çalıştırılamadı: {e}", f"Could not run scp: {e}")) from e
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
        raise ShareError(t("Sunucu zamanında yanıt vermedi.", "The server did not respond in time.")) from e
    except OSError as e:
        raise ShareError(t(f"sftp çalıştırılamadı: {e}", f"Could not run sftp: {e}")) from e
    if out.returncode != 0:
        raise ShareError(explain(out.stderr))
    return ShareResult(0, out.stdout)
