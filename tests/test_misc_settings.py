"""Kare hızı, imleç ve Windows açılınca başlat seçenekleri."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from ekran import autostart
from ekran.config import Settings

TEST_KEY = r"Software\ekran-test\Run"


@pytest.fixture
def run_key():
    yield TEST_KEY
    if sys.platform == "win32":
        import winreg

        for sub in (TEST_KEY, r"Software\ekran-test"):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, sub)
            except OSError:
                pass


@pytest.mark.skipif(sys.platform != "win32", reason="Windows kayıt defteri")
def test_autostart_toggle(run_key):
    exe = Path(r"C:\Program Files\ekran\ekran.exe")
    assert not autostart.is_enabled(run_key)
    autostart.set_enabled(True, exe, run_key)
    assert autostart.is_enabled(run_key)
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key) as k:
        assert winreg.QueryValueEx(k, "ekran")[0] == f'"{exe}"'
    autostart.set_enabled(False, exe, run_key)
    autostart.set_enabled(False, exe, run_key)  # ikinci kez: hata yok
    assert not autostart.is_enabled(run_key)


def test_autostart_unavailable_in_dev():
    assert not autostart.available()  # testler paketlenmemiş Python'da koşar


def test_fps_and_cursor_settings(tmp_path):
    Settings(fps="60", show_cursor=False).save(tmp_path)
    s = Settings.load(tmp_path)
    assert (s.fps, s.fps_value, s.show_cursor) == ("60", 60, False)
    assert Settings().fps_value is None
    (tmp_path / "ayarlar.json").write_text('{"fps": "144"}', encoding="utf-8")
    assert Settings.load(tmp_path).fps == "auto"


def test_tray_options_use_fps_and_cursor(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from ekran.ui import tray as tray_mod

    t = tray_mod.TrayApp(Settings(output_dir=tmp_path / "o", fps="15", show_cursor=False))
    o = t.options()
    assert (o.fps, o.draw_mouse) == (15, False)
    t.bar.close()
    t.frame.close()


def test_settings_dialog_new_options(qapp, tmp_path):
    from ekran.ui.settings import SettingsDialog

    dlg = SettingsDialog(Settings(output_dir=tmp_path))
    assert not dlg.autostart.isEnabled()  # geliştirme ortamı
    dlg.fps.setCurrentIndex(dlg.fps.findData("30"))
    dlg.show_cursor.setChecked(False)
    dlg._save()
    r = dlg.result_settings
    assert (r.fps, r.show_cursor) == ("30", False) and dlg.autostart_wanted is None
