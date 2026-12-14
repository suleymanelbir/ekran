"""Webhook paylaşımı: yerel bir HTTP sunucusuna gerçek multipart yükleme."""

from __future__ import annotations

import json
import threading
from email.parser import BytesParser
from email.policy import HTTP
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from ekran.config import Settings
from ekran.share.webhook import ShareError, auth_header, check_url, find_link, send_test, send_video


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        srv = self.server
        n = int(self.headers["Content-Length"])
        body = self.rfile.read(n)
        srv.requests.append({
            "path": self.path,
            "headers": dict(self.headers),
            "body": body,
            "chunked": "Transfer-Encoding" in self.headers,
        })
        self.send_response(srv.status)
        self.send_header("Content-Type", "application/json")
        payload = srv.reply.encode()
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


@pytest.fixture
def server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    srv.requests, srv.status, srv.reply = [], 200, "{}"
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    srv.url = f"http://127.0.0.1:{srv.server_address[1]}/webhook/ekran?x=1"
    yield srv
    srv.shutdown()
    srv.server_close()


def parse_multipart(req) -> dict[str, tuple[str | None, bytes]]:
    raw = b"Content-Type: " + req["headers"]["Content-Type"].encode() + b"\r\n\r\n" + req["body"]
    msg = BytesParser(policy=HTTP).parsebytes(raw)
    out = {}
    for part in msg.iter_parts():
        name = part.get_param("name", header="content-disposition")
        out[name] = (part.get_filename(), part.get_payload(decode=True))
    return out


@pytest.fixture
def video(tmp_path):
    p = tmp_path / "ekran_2026-12-14_10-00-00.mp4"
    p.write_bytes(bytes(range(256)) * 4000)  # ~1 MB, birden çok parça
    return p


def test_send_video_uploads_file_and_fields(server, video):
    seen = []
    res = send_video(server.url, video, token="gizli", duration=12.5,
                     progress=lambda a, b: seen.append((a, b)))
    assert res.status == 200
    req = server.requests[0]
    assert req["path"] == "/webhook/ekran?x=1"
    assert req["headers"]["Authorization"] == "Bearer gizli"
    assert not req["chunked"]
    parts = parse_multipart(req)
    fname, data = parts["data"]
    assert fname == video.name and data == video.read_bytes()
    assert parts["event"][1] == b"recording"
    assert parts["filename"][1] == video.name.encode()
    assert parts["size"][1] == str(video.stat().st_size).encode()
    assert parts["duration"][1] == b"12.50"
    assert seen[-1][0] == seen[-1][1] == int(req["headers"]["Content-Length"])
    assert len(seen) > 3  # parça parça gönderildi


def test_link_from_response(server, video):
    server.reply = json.dumps([{"url": "https://paylas.ornek/v/42"}])
    assert send_video(server.url, video).link == "https://paylas.ornek/v/42"


def test_no_token_no_auth_header(server, video):
    send_video(server.url, video)
    assert "Authorization" not in server.requests[0]["headers"]


def test_http_error_has_hint(server, video):
    server.status, server.reply = 404, '{"message":"not registered"}'
    with pytest.raises(ShareError, match="webhook-test"):
        send_video(server.url, video)


def test_auth_error(server, video):
    server.status = 403
    with pytest.raises(ShareError, match="Belirteç"):
        send_video(server.url, video)


def test_connection_refused(video):
    with pytest.raises(ShareError, match="Bağlanılamadı"):
        send_video("http://127.0.0.1:9/x", video, timeout=3)


def test_send_test_posts_json(server):
    res = send_test(server.url, "Basic abc")
    req = server.requests[0]
    assert res.status == 200
    assert req["headers"]["Authorization"] == "Basic abc"
    assert json.loads(req["body"])["event"] == "test"


@pytest.mark.parametrize("bad", ["", "ftp://x/y", "n8n.ornek.com/webhook", "http://"])
def test_check_url_rejects(bad):
    with pytest.raises(ShareError):
        check_url(bad)


def test_auth_header():
    assert auth_header("") is None
    assert auth_header(" abc ") == "Bearer abc"
    assert auth_header("Basic eHk=") == "Basic eHk="


def test_find_link():
    assert find_link('{"link": "https://a/b"}') == "https://a/b"
    assert find_link('{"url": "javascript:alert(1)"}') is None
    assert find_link("tamam") is None


def test_settings_roundtrip_share(tmp_path):
    s = Settings(share_enabled=True, webhook_url="https://n8n/webhook/x",
                 webhook_token="t", share_auto=True)
    s.save(tmp_path)
    raw = json.loads((tmp_path / "ayarlar.json").read_text(encoding="utf-8"))
    assert raw["share_enabled"] is True and raw["share_auto"] is True
    t = Settings.load(tmp_path)
    assert (t.share_enabled, t.webhook_url, t.webhook_token, t.share_auto) == (
        True, "https://n8n/webhook/x", "t", True)


def test_settings_share_defaults_off(tmp_path):
    (tmp_path / "ayarlar.json").write_text('{"share_enabled": "evet"}', encoding="utf-8")
    assert Settings.load(tmp_path).share_enabled is False


# --- arayüz ----------------------------------------------------------------


def test_settings_dialog_share_tab(qapp, tmp_path):
    from ekran.ui.settings import SettingsDialog

    dlg = SettingsDialog(Settings(output_dir=tmp_path))
    assert not dlg.webhook_url.isEnabled()
    dlg.share_enabled.setChecked(True)
    dlg.webhook_url.setText("n8n.yanlis")
    dlg._save()
    assert dlg.result_settings is None and dlg.tabs.currentIndex() == 1
    dlg.webhook_url.setText(" https://n8n.ornek/webhook/ekran ")
    dlg.share_auto.setChecked(True)
    dlg._save()
    new = dlg.result_settings
    assert new.share_enabled and new.share_auto
    assert new.webhook_url == "https://n8n.ornek/webhook/ekran"


def test_settings_dialog_test_button(qapp, tmp_path, server, wait_until):
    from ekran.ui.settings import SettingsDialog

    dlg = SettingsDialog(Settings(output_dir=tmp_path, share_enabled=True, webhook_url=server.url))
    dlg._test_webhook()
    assert wait_until(lambda: "Çalışıyor" in dlg.test_result.text())
    assert dlg.test_btn.isEnabled()


def test_toast_share_states(qapp, video):
    from ekran.ui.notify import DoneToast

    t = DoneToast(video, 3.0, can_share=True)
    t.popup()
    assert not t.share_btn.isHidden()
    t.set_sharing(40)
    assert "%40" in t.share_status.text() and not t.share_btn.isEnabled()
    t.set_share_failed("olmadı")
    assert t.share_btn.text().strip() == "Tekrar dene" and t.share_btn.isEnabled()
    t.set_shared("https://a/b")
    assert t.link == "https://a/b"
    t._copy_link()
    from PySide6.QtGui import QGuiApplication
    assert QGuiApplication.clipboard().text() == "https://a/b"
    t.close()
    assert DoneToast(video, None).share_btn.isHidden()


def test_tray_auto_share(qapp, tmp_path, server, video, wait_until, monkeypatch):
    from ekran.recorder import CapturePlan, RecordResult
    from ekran.ui import tray as tray_mod

    monkeypatch.setenv("APPDATA", str(tmp_path))
    app = tray_mod.TrayApp(Settings(output_dir=tmp_path, share_enabled=True,
                                    webhook_url=server.url, share_auto=True))
    server.reply = '{"url": "https://paylas/1"}'
    plan = CapturePlan(backend="gdigrab", encoder="libx264", fps=15)
    app._on_finished(RecordResult(video, 0, 2.0, 30, 0, 0, plan, ""))
    assert wait_until(lambda: app._toast and app._toast.link == "https://paylas/1")
    assert parse_multipart(server.requests[0])["duration"][1] == b"2.00"
    assert not app._share_jobs
    app._toast.close()
    app.bar.close()
    app.frame.close()
