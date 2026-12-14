"""Alan seçme katmanı, ayarlar penceresi ve tepsi bağlantıları."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtTest import QTest

from ekran.config import QUALITY_CRF, Settings
from ekran.recorder import Region
from ekran.ui.region import RegionSelector, ScreenShade, to_physical
from ekran.ui.settings import HotkeyButton, SettingsDialog, hotkey_from_key

# --- koordinat dönüşümü ---------------------------------------------------


def test_to_physical_scale_1():
    r = to_physical(QRect(10, 20, 300, 200), QRect(1920, 60, 1280, 1024), 1.0)
    assert r == Region(1930, 80, 300, 200)


def test_to_physical_scaled_screen():
    # %150 ölçekli ekran: sol üst köşe aynı, uzaklıklar 1.5 kat
    r = to_physical(QRect(100, 100, 200, 100), QRect(0, 0, 1280, 720), 1.5)
    assert r == Region(150, 150, 300, 150)


# --- seçim katmanı --------------------------------------------------------


@pytest.fixture
def shade(qapp):
    from PySide6.QtGui import QGuiApplication

    s = ScreenShade(QGuiApplication.primaryScreen())
    s.show()
    yield s
    s.close()


def _drag(widget, a: QPoint, b: QPoint):
    QTest.mousePress(widget, Qt.LeftButton, Qt.NoModifier, a)
    QTest.mouseMove(widget, (a + b) / 2)
    QTest.mouseMove(widget, b)
    QTest.mouseRelease(widget, Qt.LeftButton, Qt.NoModifier, b)


def test_drag_selects_rect(shade):
    got = []
    shade.selected.connect(got.append)
    _drag(shade, QPoint(50, 60), QPoint(250, 160))
    assert got == [QRect(50, 60, 200, 100)]


def test_reverse_drag_is_normalized(shade):
    got = []
    shade.selected.connect(got.append)
    _drag(shade, QPoint(250, 160), QPoint(50, 60))
    assert got and got[0].topLeft() == QPoint(50, 60)


def test_click_selects_whole_screen(shade):
    got = []
    shade.selected.connect(got.append)
    QTest.mouseClick(shade, Qt.LeftButton, Qt.NoModifier, QPoint(100, 100))
    assert got == [shade.rect()]


def test_tiny_drag_is_ignored(shade):
    got = []
    shade.selected.connect(got.append)
    _drag(shade, QPoint(100, 100), QPoint(108, 104))
    assert got == []


def test_escape_and_right_click_cancel(shade):
    n = []
    shade.cancelled.connect(lambda: n.append(1))
    QTest.keyClick(shade, Qt.Key_Escape)
    QTest.mouseClick(shade, Qt.RightButton, Qt.NoModifier, QPoint(10, 10))
    assert len(n) == 2


def test_selector_emits_region_and_closes(qapp):
    sel = RegionSelector()
    got = []
    sel.selected.connect(lambda r, q: got.append((r, q)))
    sel.open()
    assert sel.active and sel.shades
    shade = sel.shades[0]
    geom = shade.screen_.geometry()
    _drag(shade, QPoint(10, 10), QPoint(110, 60))
    assert not sel.active and sel.shades == []
    region, logical = got[0]
    assert region == Region(geom.x() + 10, geom.y() + 10, 100, 50)
    assert logical.topLeft() == geom.topLeft() + QPoint(10, 10)


def test_selector_cancel(qapp):
    sel = RegionSelector()
    n = []
    sel.cancelled.connect(lambda: n.append(1))
    sel.open()
    sel.cancel()
    sel.cancel()  # ikinci kez: etkisiz
    assert n == [1] and not sel.active


# --- ayarlar --------------------------------------------------------------


def test_settings_roundtrip_all_fields(tmp_path):
    s = Settings(output_dir=tmp_path / "videolar", quality="high", hotkey="Ctrl+Alt+R",
                 region_hotkey="Ctrl+Alt+A", audio="none")
    s.save(tmp_path)
    t = Settings.load(tmp_path)
    assert (t.output_dir, t.quality, t.hotkey, t.region_hotkey, t.audio) == (
        tmp_path / "videolar", "high", "Ctrl+Alt+R", "Ctrl+Alt+A", "none")
    assert t.crf == QUALITY_CRF["high"]


def test_settings_bad_values_fall_back(tmp_path):
    (tmp_path / "ayarlar.json").write_text('{"quality": "ultra", "hotkey": ""}', encoding="utf-8")
    s = Settings.load(tmp_path)
    assert s.quality == "medium" and s.hotkey == "Ctrl+Shift+R"
    (tmp_path / "ayarlar.json").write_text("[1, 2]", encoding="utf-8")
    assert Settings.load(tmp_path).quality == "medium"


def test_hotkey_from_key():
    mods = Qt.ControlModifier | Qt.ShiftModifier
    assert hotkey_from_key(Qt.Key_A, mods) == "Ctrl+Shift+A"
    assert hotkey_from_key(Qt.Key_F9, Qt.AltModifier) == "Alt+F9"
    assert hotkey_from_key(Qt.Key_5, Qt.ControlModifier | Qt.MetaModifier) == "Ctrl+Win+5"
    assert hotkey_from_key(Qt.Key_Space, mods) is None


def test_hotkey_button_captures(qapp):
    b = HotkeyButton("Ctrl+Shift+R")
    b.show()
    changed, problems = [], []
    b.changed.connect(changed.append)
    b.problem.connect(problems.append)
    b.click()  # dinlemeye başla
    assert b.isChecked()
    QTest.keyClick(b, Qt.Key_K)  # değiştiricisiz: reddedilir
    assert problems and b.isChecked()
    QTest.keyClick(b, Qt.Key_K, Qt.ControlModifier | Qt.AltModifier)
    assert changed == ["Ctrl+Alt+K"] and not b.isChecked() and b.text() == "Ctrl+Alt+K"
    b.click()
    QTest.keyClick(b, Qt.Key_Escape)  # vazgeç: eskisi kalır
    assert b.value == "Ctrl+Alt+K" and not b.isChecked()
    b.close()


def test_settings_dialog_saves(qapp, tmp_path):
    s = Settings(output_dir=tmp_path)
    dlg = SettingsDialog(s, has_mic=False)
    assert "mikrofon bulunamadı" in dlg.audio.itemText(dlg.audio.findData("mic"))
    dlg.quality_buttons["low"].click()
    assert dlg.selected_quality() == "low"
    dlg.hk_region.set_value("Ctrl+Alt+A")
    dlg.audio.setCurrentIndex(dlg.audio.findData("none"))
    dlg._save()
    new = dlg.result_settings
    assert (new.quality, new.region_hotkey, new.audio, new.output_dir) == (
        "low", "Ctrl+Alt+A", "none", tmp_path)
    assert s.quality == "medium"  # asıl ayarlar dokunulmadan kalır


def test_settings_dialog_rejects_same_hotkeys(qapp, tmp_path):
    dlg = SettingsDialog(Settings(output_dir=tmp_path))
    dlg.hk_region.set_value(dlg.hk_full.value)
    dlg._save()
    assert dlg.result_settings is None and "farklı" in dlg.error.text()


# --- tepsi ----------------------------------------------------------------


@pytest.fixture
def tray(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from ekran.ui import tray as tray_mod

    t = tray_mod.TrayApp(Settings(output_dir=tmp_path / "out"))
    yield t
    t.selector.cancel()
    t.bar.close()
    t.frame.close()


def test_tray_menu_has_region_and_settings(tray):
    texts = [a.text() for a in tray.menu.actions()]
    assert "Alan kaydet\tCtrl+Shift+A" in texts
    assert "Tam ekranı kaydet\tCtrl+Shift+R" in texts
    assert "Ayarlar…" in texts


def test_tray_options_use_settings(tray):
    tray.settings.quality = "high"
    opts = tray.options(Region(1, 2, 300, 200))
    assert opts.quality == QUALITY_CRF["high"] and opts.region == Region(1, 2, 300, 200)
    assert opts.output.parent == tray.settings.output_dir


def test_tray_region_selection_starts_recording(tray, monkeypatch, wait_until):
    started = []
    monkeypatch.setattr(tray.ctrl, "start", lambda make=None: started.append(make))
    tray.select_region()
    assert tray.selector.active
    tray._on_region_hotkey()  # seçim açıkken kısayol: iptal
    assert not tray.selector.active
    tray.select_region()
    shade = tray.selector.shades[0]
    _drag(shade, QPoint(20, 20), QPoint(220, 170))
    wait_until(lambda: started)
    assert tray._region_rect is not None and tray._region_rect.size().width() == 200


def test_tray_apply_settings(tray, tmp_path):
    new = Settings(output_dir=tmp_path / "yeni", quality="low", hotkey="Ctrl+Alt+R",
                   region_hotkey="Ctrl+Alt+A", audio="none")
    tray.apply_settings(new)
    assert tray.hotkey.text == "Ctrl+Alt+R" and tray.region_hotkey.text == "Ctrl+Alt+A"
    assert tray.audio_actions["none"].isChecked()
    assert any(a.text() == "Alan kaydet\tCtrl+Alt+A" for a in tray.menu.actions())
    assert Settings.load(Path(tmp_path) / "ekran").quality == "low"
