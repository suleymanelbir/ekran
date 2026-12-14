"""Pencere seçici: isabet testi, monitöre kırpma, seçim akışı (sahte pencere listesiyle)."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest

from ekran.config import Settings
from ekran.recorder import Region
from ekran.ui.window import (
    WindowInfo,
    WindowSelector,
    clip_to_monitor,
    intersect,
    list_windows,
    window_at,
)

A = WindowInfo(1, "Üstteki", Region(100, 100, 400, 300))
B = WindowInfo(2, "Alttaki", Region(50, 50, 800, 600))
MONS = [Region(0, 0, 1920, 1080), Region(1920, 0, 1280, 1024)]


def test_window_at_respects_z_order():
    assert window_at([A, B], 200, 200) is A
    assert window_at([A, B], 60, 60) is B
    assert window_at([A, B], 900, 900) is None
    assert window_at([A, B], 500, 100) is B  # sağ kenar dahil değil


def test_intersect():
    assert intersect(Region(0, 0, 10, 10), Region(5, 5, 10, 10)) == Region(5, 5, 5, 5)
    assert intersect(Region(0, 0, 10, 10), Region(10, 0, 5, 5)) is None


def test_clip_to_monitor():
    # ikinci monitöre taşan pencere: merkezi birincide → birincide kırpılır
    assert clip_to_monitor(Region(1500, 100, 800, 400), MONS) == Region(1500, 100, 420, 400)
    # merkezi ikincide
    assert clip_to_monitor(Region(1800, 100, 800, 400), MONS) == Region(1920, 100, 680, 400)
    # ekranın dışından taşan ekranı kaplamış pencere
    assert clip_to_monitor(Region(-8, -8, 1936, 1096), MONS) == Region(0, 0, 1920, 1080)
    # merkezi hiçbir monitörde değil (monitörler arası boşluk): en çok örtüşen
    assert clip_to_monitor(Region(1900, 1050, 100, 100), MONS) is not None
    assert clip_to_monitor(Region(5000, 5000, 10, 10), MONS) is None


def test_list_windows_excludes_own_process(qapp):
    import os

    wins = list_windows()
    assert all(isinstance(w.rect, Region) for w in wins)
    # kendi sürecimizin pencereleri listede yok
    from PySide6.QtWidgets import QWidget
    w = QWidget()
    w.setWindowTitle("ekran-test-penceresi")
    w.show()
    qapp.processEvents()
    assert not any(x.title == "ekran-test-penceresi" for x in list_windows(os.getpid()))
    w.close()


def _screen_win():
    g = QGuiApplication.primaryScreen().geometry()
    dpr = QGuiApplication.primaryScreen().devicePixelRatio()
    return g, dpr, WindowInfo(42, "Deneme", Region(g.x() + 100, g.y() + 80, round(300 * dpr), round(200 * dpr)))


def test_selector_hover_and_click(qapp, monkeypatch):
    import ekran.ui.window as wmod

    g, dpr, win = _screen_win()
    fronted = []
    monkeypatch.setattr(wmod, "bring_to_front", fronted.append)
    sel = WindowSelector(lister=lambda: [win])
    got = []
    sel.selected.connect(lambda r, q: got.append((r, q)))
    sel.open()
    shade = next(s for s in sel.shades if s.screen_ is QGuiApplication.primaryScreen())
    inside = QPoint(round(150 / dpr), round(120 / dpr))
    # Önce başka yere: imleç (önceki testlerden) zaten oradaysa Qt hareket olayı üretmez
    QTest.mouseMove(shade, QPoint(g.width() - 3, g.height() - 3))
    QTest.mouseMove(shade, inside)
    assert shade.hover is win
    QTest.mouseClick(shade, Qt.LeftButton, pos=inside)
    assert not sel.active and fronted == [42]
    region, logical = got[0]
    assert region == win.rect
    assert logical.topLeft() == g.topLeft() + QPoint(round(100 / dpr), round(80 / dpr))


def test_selector_empty_click_is_whole_screen(qapp):
    g, dpr, win = _screen_win()
    sel = WindowSelector(lister=lambda: [win])
    got = []
    sel.selected.connect(lambda r, q: got.append(r))
    sel.open()
    shade = next(s for s in sel.shades if s.screen_ is QGuiApplication.primaryScreen())
    QTest.mouseClick(shade, Qt.LeftButton, pos=QPoint(g.width() - 5, g.height() - 5))
    assert got == [Region(g.x(), g.y(), round(g.width() * dpr), round(g.height() * dpr))]


def test_selector_escape_and_right_click_cancel(qapp):
    sel = WindowSelector(lister=list)
    n = []
    sel.cancelled.connect(lambda: n.append(1))
    sel.open()
    QTest.keyClick(sel.shades[0], Qt.Key_Escape)
    sel.open()
    QTest.mouseClick(sel.shades[0], Qt.RightButton)
    assert n == [1, 1] and not sel.active


def test_tray_window_menu_and_hotkey(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from ekran.ui import tray as tray_mod

    t = tray_mod.TrayApp(Settings(output_dir=tmp_path / "out"))
    t.win_selector._lister = list
    assert t.act_window.text().startswith("Pencere kaydet") and "Ctrl+Shift+E" in t.act_window.text()
    assert len(t.hotkeys) == 6  # tam ekran, alan, pencere, görüntü, duraklat, çizim
    t._on_window_hotkey()
    assert t.win_selector.active
    t.select_region()  # pencere seçimi açıkken alan seçici açılmaz
    assert not t.selector.active
    t._on_window_hotkey()
    assert not t.win_selector.active
    t.bar.close()
    t.frame.close()


def test_settings_window_hotkey(qapp, tmp_path):
    from ekran.ui.settings import SettingsDialog

    Settings(window_hotkey="Ctrl+Alt+W").save(tmp_path)
    assert Settings.load(tmp_path).window_hotkey == "Ctrl+Alt+W"
    dlg = SettingsDialog(Settings(output_dir=tmp_path))
    dlg.hk_window.set_value(dlg.hk_region.value)
    dlg._save()
    assert dlg.result_settings is None
    dlg.hk_window.set_value("Ctrl+Alt+P")
    dlg._save()
    assert dlg.result_settings.window_hotkey == "Ctrl+Alt+P"
