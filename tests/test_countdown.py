"""Kayıt öncesi geri sayım."""

from __future__ import annotations

from PySide6.QtCore import QRect, Qt
from PySide6.QtTest import QTest

from ekran.config import Settings
from ekran.ui.countdown import CountdownOverlay


def _fast(ov: CountdownOverlay) -> CountdownOverlay:
    ov._timer.setInterval(20)
    return ov


def test_counts_down_and_finishes(qapp, wait_until):
    ov = _fast(CountdownOverlay())
    done = []
    ov.finished.connect(lambda: done.append(1))
    ov.start(3, QRect(0, 0, 1000, 800))
    assert ov.active and ov.remaining == 3 and ov.isVisible()
    assert abs(ov.geometry().center().x() - 500) <= 2
    assert wait_until(lambda: done, timeout=3)
    assert not ov.active and not ov.isVisible() and done == [1]


def test_click_cancels(qapp):
    ov = CountdownOverlay()
    got = []
    ov.cancelled.connect(lambda: got.append("iptal"))
    ov.finished.connect(lambda: got.append("bitti"))
    ov.start(5, QRect(0, 0, 400, 400))
    QTest.mouseClick(ov, Qt.LeftButton)
    assert got == ["iptal"] and not ov.active
    ov.cancel()  # ikinci kez: sinyal yok
    assert got == ["iptal"]


def test_settings_countdown_field(tmp_path):
    Settings(countdown="5").save(tmp_path)
    assert Settings.load(tmp_path).countdown_seconds == 5
    (tmp_path / "ayarlar.json").write_text('{"countdown": "7"}', encoding="utf-8")
    assert Settings.load(tmp_path).countdown_seconds == 0


def _tray(tmp_path, monkeypatch, countdown):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from ekran.ui import tray as tray_mod

    t = tray_mod.TrayApp(Settings(output_dir=tmp_path, countdown=countdown))
    starts = []
    monkeypatch.setattr(t.ctrl, "start", lambda make=None: starts.append(make))
    _fast(t.countdown)
    return t, starts


def test_tray_without_countdown_starts_at_once(qapp, tmp_path, monkeypatch):
    t, starts = _tray(tmp_path, monkeypatch, "0")
    t.toggle_recording()
    assert starts == [None] and not t.countdown.active
    t.bar.close()
    t.frame.close()


def test_tray_countdown_then_start(qapp, tmp_path, monkeypatch, wait_until):
    t, starts = _tray(tmp_path, monkeypatch, "3")
    t.toggle_recording()
    assert t.countdown.active and starts == []
    assert wait_until(lambda: starts, timeout=3)
    assert starts == [None]
    t.bar.close()
    t.frame.close()


def test_tray_hotkey_again_cancels_countdown(qapp, tmp_path, monkeypatch, wait_until):
    t, starts = _tray(tmp_path, monkeypatch, "10")
    t.countdown._timer.setInterval(1000)
    t.toggle_recording()
    assert t.countdown.active
    t.toggle_recording()  # aynı kısayol: iptal
    assert not t.countdown.active
    t._on_region_hotkey()  # iptal sonrası alan kısayolu yeniden seçici açar, kayıt başlamaz
    assert starts == []
    t.selector.cancel()
    t.bar.close()
    t.frame.close()


def test_region_selection_uses_countdown(qapp, tmp_path, monkeypatch, wait_until):
    from ekran.recorder import Region

    t, starts = _tray(tmp_path, monkeypatch, "3")
    t._on_region_selected(Region(0, 0, 640, 360), QRect(0, 0, 640, 360))
    assert wait_until(lambda: t.countdown.active, timeout=3)
    assert wait_until(lambda: starts, timeout=3)
    assert callable(starts[0])  # alan kaydının fabrikası
    t.bar.close()
    t.frame.close()


def test_settings_dialog_countdown(qapp, tmp_path):
    from ekran.ui.settings import SettingsDialog

    dlg = SettingsDialog(Settings(output_dir=tmp_path))
    assert dlg.countdown.currentData() == "0"
    dlg.countdown.setCurrentIndex(dlg.countdown.findData("3"))
    dlg._save()
    assert dlg.result_settings.countdown == "3"
