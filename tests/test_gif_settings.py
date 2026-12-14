"""GIF ayarları ve uzun videoda uyarı."""

from __future__ import annotations

import pytest

from ekran import convert
from ekran.config import Settings


def test_gif_frames():
    assert convert.gif_frames(30, 10) == 300
    assert convert.gif_frames(None, 10) == 0


def test_settings_gif_fields(tmp_path):
    Settings(gif_fps="15", gif_width="640").save(tmp_path)
    s = Settings.load(tmp_path)
    assert (s.gif_fps, s.gif_width) == ("15", "640")
    (tmp_path / "ayarlar.json").write_text('{"gif_fps": "99", "gif_width": "abc"}', encoding="utf-8")
    s = Settings.load(tmp_path)
    assert (s.gif_fps, s.gif_width) == ("10", "960")


@pytest.fixture(autouse=True)
def _close_toasts(qapp):
    """Açık kalan kart sonraki testlerin fare olaylarını yutmasın."""
    yield
    from PySide6.QtWidgets import QApplication

    from ekran.ui.notify import DoneToast

    for w in QApplication.topLevelWidgets():
        if isinstance(w, DoneToast):
            w.close()


def _toast(tmp_path, duration, **kw):
    from ekran.ui.notify import DoneToast

    f = tmp_path / "a.mp4"
    f.write_bytes(b"v")
    t = DoneToast(f, duration, can_blur=True, **kw)
    got = []
    t.gif_requested.connect(lambda: got.append("gif"))
    t.trim_requested.connect(lambda: got.append("kirp"))
    t.show()
    return t, got


def test_short_video_makes_gif_at_once(qapp, tmp_path):
    t, got = _toast(tmp_path, 12.0)
    t.gif_btn.click()
    assert got == ["gif"]


def test_long_video_warns_then_force(qapp, tmp_path):
    t, got = _toast(tmp_path, 95.0, gif_fps=10)
    t.gif_btn.click()
    assert got == [] and t.gif_status.state == "error"
    assert "950 kare" in t.gif_status.text() and 'href="trim"' in t.gif_status.text()
    t._on_gif_link("force")
    assert got == ["gif"]


def test_long_video_warning_offers_trim(qapp, tmp_path):
    t, got = _toast(tmp_path, 95.0)
    t.gif_btn.click()
    t._on_gif_link("trim")
    assert got == ["kirp"]


def test_fps_changes_threshold(qapp, tmp_path):
    t, got = _toast(tmp_path, 50.0, gif_fps=5)  # 250 kare: uyarı yok
    t.gif_btn.click()
    assert got == ["gif"]


def test_tray_passes_gif_settings(qapp, tmp_path, monkeypatch, wait_until):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from ekran.ui import tray as tray_mod

    calls = []

    def fake_make_gif(path, fps, max_width, progress):
        calls.append((fps, max_width))
        return tmp_path / "a.gif"

    monkeypatch.setattr(tray_mod.convert, "make_gif", fake_make_gif)
    t = tray_mod.TrayApp(Settings(output_dir=tmp_path, gif_fps="15", gif_width="480"))
    t.make_gif(tmp_path / "a.mp4")  # işi kendisi başlatır
    assert wait_until(lambda: calls)
    assert calls == [(15, 480)]
    t.bar.close()
    t.frame.close()


def test_settings_dialog_gif(qapp, tmp_path):
    from ekran.ui.settings import SettingsDialog

    dlg = SettingsDialog(Settings(output_dir=tmp_path))
    dlg.gif_fps.setCurrentIndex(dlg.gif_fps.findData("20"))
    dlg.gif_width.setCurrentIndex(dlg.gif_width.findData("1280"))
    dlg._save()
    r = dlg.result_settings
    assert (r.gif_fps, r.gif_width) == ("20", "1280")
