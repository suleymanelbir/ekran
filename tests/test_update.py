"""Yeni sürüm denetimi: sürüm karşılaştırma, yanıt ayrıştırma ve tepsideki bildirim."""

from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from ekran import __version__, update
from ekran.config import Settings

_REAL_FETCH = update.fetch_latest  # conftest testlerde bunu ağsız sürümle değiştirir


def test_parse_version():
    assert update.parse_version("v0.4.0") == (0, 4, 0)
    assert update.parse_version("0.5") == (0, 5, 0)
    assert update.parse_version("1.2.3-beta") == (1, 2, 3)
    assert update.parse_version("sürüm") is None


def test_is_newer():
    assert update.is_newer("v0.10.0", "0.9.9")  # sayısal karşılaştırma, metin değil
    assert not update.is_newer("0.4.0", "0.4.0")
    assert not update.is_newer("0.3.9", "0.4.0")
    assert not update.is_newer("bozuk", "0.4.0")


def test_due():
    assert update.due("")
    assert update.due("bozuk")
    assert not update.due("1000", now=1000 + 3600)
    assert update.due("1000", now=1000 + update.CHECK_INTERVAL + 1)
    assert update.due("99999999999", now=1000)  # saat geri alınmışsa yine denetle


def test_parse_release_keeps_only_github_pages():
    rel = update.parse_release({"tag_name": "v0.5.0", "html_url": "https://github.com/x/y/releases/tag/v0.5.0"})
    assert rel == update.Release("0.5.0", "https://github.com/x/y/releases/tag/v0.5.0")
    rel = update.parse_release({"tag_name": "v0.5.0", "html_url": "https://kotu.example/indir"})
    assert rel.url == update.RELEASES_URL
    with pytest.raises(update.UpdateError):
        update.parse_release({"tag_name": "son"})
    with pytest.raises(update.UpdateError):
        update.parse_release([1, 2])


def test_fetch_latest_from_local_server():
    seen = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            seen["ua"] = self.headers.get("User-Agent")
            body = json.dumps({"tag_name": "v9.0.0", "html_url": "https://github.com/a/b"}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        rel = _REAL_FETCH(url=f"http://127.0.0.1:{srv.server_port}/latest")
    finally:
        srv.shutdown()
    assert rel.version == "9.0.0" and seen["ua"] == f"ekran/{__version__}"


@pytest.fixture
def tray(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from ekran.ui import tray as tray_mod

    t = tray_mod.TrayApp(Settings(output_dir=tmp_path))
    messages = []
    monkeypatch.setattr(t.tray, "showMessage", lambda *a: messages.append(a))
    yield t, tray_mod, messages
    t.bar.close()
    t.frame.close()
    if t._about_dlg:
        t._about_dlg.close()


def _serve(monkeypatch, tray_mod, version):
    monkeypatch.setattr(tray_mod.update, "fetch_latest",
                        lambda: update.Release(version, "https://github.com/suleymanelbir/ekran/releases/tag/v" + version))


def test_newer_release_announced_once(tray, monkeypatch, wait_until):
    t, tray_mod, messages = tray
    _serve(monkeypatch, tray_mod, "99.0.0")
    opened = []
    monkeypatch.setattr(tray_mod.QDesktopServices, "openUrl", lambda url: opened.append(url.toString()))
    t.check_update()
    assert wait_until(lambda: t.latest is not None)
    assert t.act_update.isVisible() and "99.0.0" in t.act_update.text()
    assert len(messages) == 1 and "99.0.0" in messages[0][0]
    assert t.settings.update_seen == "99.0.0" and t.settings.update_last
    assert Settings.load().update_seen == "99.0.0"  # diske yazıldı
    t._on_message_clicked()  # bildirime tıklamak indirme sayfasını açar
    assert opened == ["https://github.com/suleymanelbir/ekran/releases/tag/v99.0.0"]
    # aynı sürüm ikinci kez kendiliğinden bildirilmez
    t.check_update()
    assert wait_until(lambda: not t._update_job.running)
    wait_until(lambda: False, timeout=0.2)
    assert len(messages) == 1


def test_up_to_date_manual_check_says_so(tray, monkeypatch, wait_until):
    t, tray_mod, messages = tray
    _serve(monkeypatch, tray_mod, __version__)
    t.check_update(manual=True)
    assert wait_until(lambda: messages)
    assert messages[0][0] == "ekran güncel" and not t.act_update.isVisible()


def test_auto_check_silent_when_offline(tray, wait_until):
    t, _tray_mod, messages = tray  # conftest: ağ kapalı
    t.check_update()
    assert wait_until(lambda: not t._update_job.running)
    wait_until(lambda: False, timeout=0.2)
    assert messages == [] and t.latest is None


def test_check_respects_setting_and_interval(tray, monkeypatch):
    t, _tray_mod, _ = tray
    calls = []
    monkeypatch.setattr(t, "check_update", lambda manual=False: calls.append(manual))
    t.settings.update_check = False
    t._maybe_check_update()
    t.settings.update_check, t.settings.update_last = True, f"{time.time() - 60:.0f}"  # az önce denetlendi
    t._maybe_check_update()
    assert calls == []
    t.settings.update_last = ""
    t._maybe_check_update()
    assert calls == [False]


def test_about_dialog_check_button(tray, monkeypatch, wait_until):
    t, tray_mod, _ = tray
    _serve(monkeypatch, tray_mod, "99.0.0")
    t.open_about()
    dlg = t._about_dlg
    assert dlg.check_btn is not None and not dlg.update_note.isVisible()
    dlg.check_btn.click()
    assert wait_until(lambda: "99.0.0" in dlg.update_note.text())
    assert dlg.check_btn.isEnabled()


def test_settings_roundtrip_update_fields(tmp_path):
    s = Settings(update_check=False, update_last="123", update_seen="0.5.0")
    s.save(tmp_path)
    got = Settings.load(tmp_path)
    assert (got.update_check, got.update_last, got.update_seen) == (False, "123", "0.5.0")
    assert Settings.load(tmp_path / "yok").update_check is True
