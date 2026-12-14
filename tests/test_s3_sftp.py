"""MinIO/S3 ve SFTP paylaşımı."""

from __future__ import annotations

import hashlib
import hmac
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

import pytest

from ekran import share
from ekran.config import Settings
from ekran.share import ShareError, s3, sftp
from ekran.share.s3 import S3Config

AK, SK = "ekranAK", "ekran/gizli+anahtar"


# --- S3: imzayı bağımsız doğrulayan sahte sunucu ------------------------------


def verify_sigv4(method: str, raw_path: str, headers: dict[str, str], secret: str) -> bool:
    """Ayrı yazılmış SigV4 doğrulayıcısı (ekran'ın koduna dayanmaz)."""
    auth = headers["Authorization"]
    fields = dict(p.strip().split("=", 1) for p in auth.split(" ", 1)[1].split(","))
    _, date, region, service, _ = fields["Credential"].split("/")
    names = fields["SignedHeaders"].split(";")
    lower = {k.lower(): v.strip() for k, v in headers.items()}
    canon_headers = "".join(f"{n}:{lower[n]}\n" for n in names)
    creq = f"{method}\n{raw_path}\n\n{canon_headers}\n{fields['SignedHeaders']}\n{lower['x-amz-content-sha256']}"
    amz = lower["x-amz-date"]
    sts = "AWS4-HMAC-SHA256\n" + amz + "\n" + f"{date}/{region}/{service}/aws4_request\n" + \
        hashlib.sha256(creq.encode()).hexdigest()
    k = ("AWS4" + secret).encode()
    for part in (date, region, service, "aws4_request"):
        k = hmac.new(k, part.encode(), hashlib.sha256).digest()
    return hmac.compare_digest(hmac.new(k, sts.encode(), hashlib.sha256).hexdigest(), fields["Signature"])


class _S3(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def _check(self) -> bool:
        ok = verify_sigv4(self.command, self.path, dict(self.headers), SK)
        if not ok:
            body = b"<Error><Code>SignatureDoesNotMatch</Code><Message>no</Message></Error>"
            self.send_response(403)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        return ok

    def do_PUT(self):
        data = self.rfile.read(int(self.headers["Content-Length"]))
        if not self._check():
            return
        bucket = self.path.split("/")[1]
        if bucket != "videolar":
            body = b"<Error><Code>NoSuchBucket</Code><Message>The bucket does not exist</Message></Error>"
            self.send_response(404)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.server.objects[unquote(self.path)] = (data, self.headers["Content-Type"])
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_HEAD(self):
        if not self._check():
            return
        self.send_response(200 if self.path == "/videolar" else 404)
        self.send_header("Content-Length", "0")
        self.end_headers()


@pytest.fixture
def s3_server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _S3)
    srv.objects = {}
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    srv.endpoint = f"http://127.0.0.1:{srv.server_address[1]}"
    yield srv
    srv.shutdown()
    srv.server_close()


@pytest.fixture
def video(tmp_path):
    p = tmp_path / "ekran 2026-12-14 ğüş.mp4"  # boşluk ve Türkçe karakter: yol kodlaması
    p.write_bytes(b"\x00\x01video" * 50_000)
    return p


def cfg(server, **kw) -> S3Config:
    base = {"endpoint": server.endpoint, "bucket": "videolar", "access_key": AK,
            "secret_key": SK, "prefix": "ekran/"}
    return S3Config(**{**base, **kw})


def test_presign_matches_aws_test_vector():
    # AWS belgelerindeki örnek (GET examplebucket/test.txt, 24 saat)
    q = s3.presign_get("examplebucket.s3.amazonaws.com", "/test.txt", "AKIAIOSFODNN7EXAMPLE",
                       "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY", "us-east-1", "20130524T000000Z", 86400)
    assert q.endswith("X-Amz-Signature=aeeed9bbccd4d02ee5c0109b86d86835f995330da4c265957d157751f604d404")


def test_s3_upload_signed_and_stored(s3_server, video):
    seen = []
    res = s3.upload(cfg(s3_server), video, progress=lambda a, b: seen.append(a))
    data, ctype = s3_server.objects[f"/videolar/ekran/{video.name}"]
    assert data == video.read_bytes() and ctype == "video/mp4"
    assert seen[-1] == video.stat().st_size
    assert res.link.startswith(f"{s3_server.endpoint}/videolar/ekran/ekran%202026-12-14%20")
    assert "X-Amz-Signature=" in res.link and "X-Amz-Expires=604800" in res.link


def test_s3_public_url_link(s3_server, video):
    res = s3.upload(cfg(s3_server, public_url="https://cdn.ornek.com/v/", prefix=""), video)
    assert res.link == "https://cdn.ornek.com/v/ekran%202026-12-14%20%C4%9F%C3%BC%C5%9F.mp4"


def test_s3_wrong_secret_hint(s3_server, video):
    with pytest.raises(ShareError, match="Gizli anahtar"):
        s3.upload(cfg(s3_server, secret_key="yanlis"), video)


def test_s3_missing_bucket_hint(s3_server, video):
    with pytest.raises(ShareError, match="Kova yok"):
        s3.upload(cfg(s3_server, bucket="yok"), video)


def test_s3_check_bucket(s3_server):
    assert s3.check_bucket(cfg(s3_server)).status == 200
    with pytest.raises(ShareError, match="bulunamadı"):
        s3.check_bucket(cfg(s3_server, bucket="baska"))


@pytest.mark.parametrize("bad", [
    {"endpoint": "minio.ornek.com"}, {"bucket": " "}, {"access_key": ""}, {"secret_key": ""},
])
def test_s3_config_check(bad):
    base = {"endpoint": "https://m", "bucket": "b", "access_key": "a", "secret_key": "s"}
    with pytest.raises(ShareError):
        S3Config(**{**base, **bad}).check()


def test_signing_key_aws_example():
    # AWS SigV4 belgelerindeki imza anahtarı örneği (iam, us-east-1, 20120215)
    k = s3.signing_key("wJalrXUtnFEMI/K7MDENG+bPxRfiCYEXAMPLEKEY", "20120215", "us-east-1", "iam")
    assert k.hex() == "f4780e2d9f65fa895f9c67b32ce1baf0b0d8a43505a000a1a9e090d414db404d"


# --- paylaşım yönlendirici ------------------------------------------------------


def test_dispatch_s3_from_settings(s3_server, video):
    s = Settings(share_enabled=True, share_target="s3", s3_endpoint=s3_server.endpoint,
                 s3_bucket="videolar", s3_access_key=AK, s3_secret_key=SK)
    assert share.ready(s)
    assert share.upload(s, video).link
    assert "videolar" in share.check(s)
    assert not share.ready(Settings(share_enabled=True, share_target="s3"))
    assert not share.ready(Settings(share_enabled=False, webhook_url="https://x"))


def test_settings_roundtrip_targets(tmp_path):
    Settings(share_target="sftp", sftp_host="h", sftp_port="2222", s3_secret_key="k").save(tmp_path)
    t = Settings.load(tmp_path)
    assert (t.share_target, t.sftp_host, t.sftp_port, t.s3_secret_key) == ("sftp", "h", "2222", "k")
    (tmp_path / "ayarlar.json").write_text('{"share_target": "ftp"}', encoding="utf-8")
    assert Settings.load(tmp_path).share_target == "webhook"


def test_settings_dialog_target_switch(qapp, tmp_path):
    from ekran.ui.settings import SettingsDialog

    dlg = SettingsDialog(Settings(output_dir=tmp_path))
    dlg.share_enabled.setChecked(True)
    dlg.share_target.setCurrentIndex(dlg.share_target.findData("sftp"))
    assert dlg.share_stack.currentIndex() == 2 and not dlg.test_btn.isEnabled()
    dlg.sftp_host.setText("sunucu.ornek.com")
    dlg.sftp_user.setText("ali")
    assert dlg.test_btn.isEnabled()
    dlg.sftp_port.setText("70000")
    dlg._save()
    assert dlg.result_settings is None and "65535" in dlg.error.text()
    dlg.sftp_port.setText("2222")
    dlg._save()
    r = dlg.result_settings
    assert (r.share_target, r.sftp_host, r.sftp_user, r.sftp_port) == ("sftp", "sunucu.ornek.com", "ali", "2222")


# --- SFTP -------------------------------------------------------------------------


def test_scp_command(tmp_path):
    key = tmp_path / "id_ed25519"
    key.write_text("x")
    c = sftp.SftpConfig("sunucu", "ali", 2222, "/srv/v/", str(key), "")
    cmd = sftp.build_command(c, Path("C:/x/ekran.mp4"), scp=Path("scp.exe"))
    assert cmd[:3] == ["scp.exe", "-B", "-q"]
    assert ["-P", "2222"] == cmd[3:5]
    assert "BatchMode=yes" in cmd and "StrictHostKeyChecking=accept-new" in cmd
    assert cmd[cmd.index("-i") + 1] == str(key)
    assert cmd[-1] == "ali@sunucu:/srv/v/ekran.mp4"
    assert sftp.remote_target(sftp.SftpConfig("s", "u"), "a.mp4") == "u@s:a.mp4"


@pytest.mark.parametrize("bad", [
    {"host": "kötü host"}, {"host": ""}, {"user": "a@b"}, {"port": 0},
    {"remote_dir": "/tmp/$(rm)"}, {"key_file": "C:/yok/anahtar"},
])
def test_sftp_config_check(bad):
    base = {"host": "h", "user": "u"}
    with pytest.raises(ShareError):
        sftp.SftpConfig(**{**base, **bad}).check()


def test_sftp_error_hints():
    assert "authorized_keys" in sftp.explain("ali@h: Permission denied (publickey).")
    assert "çözülemedi" in sftp.explain("ssh: Could not resolve hostname x: No such host is known.")
    assert "known_hosts" in sftp.explain("Host key verification failed.")


def test_sftp_upload_failure_is_explained(video, tmp_path):
    # 1. bağlantı noktasında dinleyen yok: scp hata vermeli, ShareError'a çevrilmeli
    try:
        sftp.find_scp()
    except ShareError:
        pytest.skip("scp yok")
    c = sftp.SftpConfig("127.0.0.1", "kimse", 1)
    with pytest.raises(ShareError):
        sftp.upload(c, video)


def test_now_param_is_used_for_dates(s3_server, video):
    when = datetime(2026, 12, 14, 8, 30, tzinfo=UTC)
    res = s3.upload(cfg(s3_server), video, now=when)
    assert "X-Amz-Date=20261214T083000Z" in res.link
