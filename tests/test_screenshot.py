"""Ekran görüntüsü ve duraklatma kısayolu."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QRect

from ekran import screenshot
from ekran.config import Settings
from ekran.convert import ConvertError
from ekran.recorder import Region


def test_shot_command_region(tmp_path):
    cmd = screenshot.shot_command(Region(10, 20, 300, 200), tmp_path / "a.png")
    assert cmd[cmd.index("-offset_x") + 1] == "10" and cmd[cmd.index("-offset_y") + 1] == "20"
    assert cmd[cmd.index("-video_size") + 1] == "300x200"
    assert cmd[cmd.index("-draw_mouse") + 1] == "0"
    assert cmd[cmd.index("-frames:v") + 1] == "1"
    # 1 kare/sn gdigrab'ı ~7 sn bekletiyor
    assert cmd[cmd.index("-framerate") + 1] != "1"


def test_shot_command_whole_desktop(tmp_path):
    assert "-offset_x" not in screenshot.shot_command(None, tmp_path / "a.png")


def test_tiny_region_rejected(tmp_path):
    with pytest.raises(ConvertError):
        screenshot.take_screenshot(Region(0, 0, 1, 50), tmp_path / "a.png")


def test_default_shot_path_uses_template(tmp_path):
    s = Settings(output_dir=tmp_path, name_template="goruntu_{yil}")
    p = screenshot.default_shot_path(s)
    assert p.suffix == ".png" and p.name.startswith("goruntu_") and p.parent == tmp_path
    p.write_bytes(b"x")
    assert screenshot.default_shot_path(s).stem.endswith("_2")


def test_settings_new_hotkeys_saved(tmp_path):
    Settings(shot_hotkey="Ctrl+Alt+S", pause_hotkey="Ctrl+Alt+P").save(tmp_path)
    s = Settings.load(tmp_path)
    assert (s.shot_hotkey, s.pause_hotkey) == ("Ctrl+Alt+S", "Ctrl+Alt+P")


@pytest.fixture
def tray(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from ekran.ui import tray as tray_mod

    t = tray_mod.TrayApp(Settings(output_dir=tmp_path))
    yield t, tray_mod
    t.selector.cancel()
    t.bar.close()
    t.frame.close()


def _png(path):
    from PySide6.QtGui import QColor, QImage

    img = QImage(40, 30, QImage.Format_RGB32)
    img.fill(QColor("#ff0000"))
    img.save(str(path))
    return path


def test_tray_shot_flow(tray, monkeypatch, wait_until):
    t, tray_mod = tray
    calls = []

    def fake(region, out):
        calls.append(region)
        return _png(out)

    monkeypatch.setattr(tray_mod.screenshot, "take_screenshot", fake)
    from PySide6.QtWidgets import QApplication

    QApplication.clipboard().clear()
    t.take_shot()
    assert t.selector.active and t._shot
    t.selector.selected.emit(Region(5, 6, 40, 30), QRect(5, 6, 40, 30))
    assert wait_until(lambda: t._last_shot)
    assert calls == [Region(5, 6, 40, 30)]
    assert t._last_shot[1].suffix == ".png" and t._last_shot[1].is_file()
    assert QApplication.clipboard().image().width() == 40
    assert t.ctrl.state == tray_mod.IDLE  # kayıt başlamadı


def test_shot_cancel_resets_mode(tray):
    t, _ = tray
    t._on_shot_hotkey()
    assert t.selector.active and t._shot
    t._on_shot_hotkey()  # ikinci basış iptal eder
    assert not t.selector.active and not t._shot


def test_shot_not_while_recording(tray, monkeypatch):
    t, tray_mod = tray
    monkeypatch.setattr(t.ctrl, "state", tray_mod.RECORDING, raising=False)
    t.take_shot()
    assert not t.selector.active


def test_pause_hotkey(tray, monkeypatch):
    t, tray_mod = tray
    toggled = []
    monkeypatch.setattr(t.ctrl, "toggle_pause", lambda: toggled.append(1))
    t._on_pause_hotkey()  # boşta: bir şey yapmaz
    assert toggled == []
    monkeypatch.setattr(t.ctrl, "state", tray_mod.RECORDING, raising=False)
    t._on_pause_hotkey()
    assert toggled == [1]


def test_tray_registers_all_hotkeys(tray):
    t, _ = tray
    assert [h.text for h in t.hotkeys][-3:] == ["Ctrl+Shift+4", "Ctrl+Shift+F9", "Ctrl+Shift+F8"]


def test_settings_dialog_hotkeys(qapp, tmp_path):
    from ekran.ui.settings import SettingsDialog

    dlg = SettingsDialog(Settings(output_dir=tmp_path))
    dlg.hk_shot.value = "Ctrl+Shift+R"  # tam ekranla çakışıyor
    assert not dlg._validate()
    dlg.hk_shot.value = "Ctrl+Alt+4"
    dlg._save()
    assert dlg.result_settings.shot_hotkey == "Ctrl+Alt+4"
    assert dlg.result_settings.pause_hotkey == "Ctrl+Shift+F9"


def test_resolve_window_title():
    from ekran.cli import resolve_window

    titles = ["main.py - ekran - Visual Studio Code", "Adsız - Not Defteri", "Visual Studio Code"]
    assert resolve_window("Visual Studio Code", titles) == "Visual Studio Code"  # tam eşleşme önce
    assert resolve_window("not defteri", titles) == "Adsız - Not Defteri"
    assert resolve_window("ekran - visual", titles) == titles[0]
    assert resolve_window("yok", titles) is None


def test_cli_record_unknown_window(monkeypatch, capsys):
    import ekran.ui.window as wmod
    from ekran import cli

    monkeypatch.setattr(wmod, "list_windows", lambda: [wmod.WindowInfo(1, "Hesap Makinesi", Region(0, 0, 10, 10))])
    assert cli.main(["record", "--window", "olmayan-pencere", "--duration", "1"]) == 2
    err = capsys.readouterr().err
    assert "olmayan-pencere" in err and "Hesap Makinesi" in err
