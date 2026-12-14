"""Kayıt sırasında ekrana çizim: tuval, araç çubuğu ve tepsi bağlantısı."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtTest import QTest

from ekran.ui.draw import COLORS, DrawCanvas, DrawOverlay, Shape, arrow_head


def drag(w, a, b, steps=5):
    QTest.mousePress(w, Qt.LeftButton, pos=QPoint(*a))
    for i in range(1, steps + 1):
        QTest.mouseMove(w, QPoint(a[0] + (b[0] - a[0]) * i // steps, a[1] + (b[1] - a[1]) * i // steps))
    QTest.mouseRelease(w, Qt.LeftButton, pos=QPoint(*b))


def render(w) -> QImage:
    img = QImage(w.size(), QImage.Format_ARGB32)
    img.fill(QColor("#202020"))
    p = QPainter(img)
    w.render(p, QPoint())
    p.end()
    return img


def test_arrow_head_points_back():
    head = arrow_head(QPointF(0, 0), QPointF(100, 0))
    assert head[0] == QPointF(100, 0)
    assert all(p.x() < 100 for p in (head[1], head[2]))
    assert head[1].y() * head[2].y() < 0  # iki yana açılır


def test_canvas_tools_undo_clear(qapp):
    c = DrawCanvas()
    c.setGeometry(0, 0, 400, 300)
    c.set_drawing(True)
    try:
        drag(c, (20, 20), (120, 60))                    # kalem
        assert len(c.shapes) == 1 and c.shapes[0].tool == "pen" and len(c.shapes[0].points) > 2
        QTest.keyClick(c, Qt.Key_A)
        drag(c, (50, 200), (300, 150))                  # ok
        QTest.keyClick(c, Qt.Key_B)
        c.set_color(COLORS[3])
        drag(c, (200, 40), (360, 120))                  # kutu
        assert [s.tool for s in c.shapes] == ["pen", "arrow", "box"]
        assert len(c.shapes[1].points) == 2 and c.shapes[2].color == COLORS[3]
        QTest.mouseClick(c, Qt.LeftButton, pos=QPoint(10, 10))  # tık: çizim değil
        assert len(c.shapes) == 3
        # çizimler ekranda: kutunun kenarı mavi
        img = render(c)
        edge = QColor(img.pixel(280, 40))
        assert edge.blue() > 200 and edge.red() < 80
        QTest.keyClick(c, Qt.Key_Z, Qt.ControlModifier)
        assert [s.tool for s in c.shapes] == ["pen", "arrow"]
        got = []
        c.finished.connect(lambda: got.append(1))
        QTest.mouseClick(c, Qt.RightButton, pos=QPoint(10, 10))  # sağ tık: çizimden çık
        assert got == [1] and len(c.shapes) == 2                # çizimler silinmez
        QTest.keyClick(c, Qt.Key_Delete)
        assert c.shapes == []
        QTest.keyClick(c, Qt.Key_Escape)
        assert got == [1, 1]
    finally:
        c.close()


def test_canvas_leaves_drawings_click_through(qapp):
    c = DrawCanvas()
    c.setGeometry(0, 0, 200, 200)
    c.set_drawing(True)
    assert not c.testAttribute(Qt.WA_TransparentForMouseEvents)
    assert not c.windowFlags() & Qt.WindowTransparentForInput
    c.shapes.append(Shape("box", COLORS[0], [QPointF(10, 10), QPointF(90, 90)]))
    c.set_drawing(False)
    assert c.isVisible() and c.windowFlags() & Qt.WindowTransparentForInput  # çizim kalır, tık geçer
    c.clear()
    assert not c.isVisible()  # boşsa gizlenir
    c.close()


def test_overlay_toggle_and_stop(qapp, monkeypatch):
    from ekran.ui.hotkey import GlobalHotkey

    # ekransız (offscreen) Qt'de gerçek kısayol kaydı olmaz: kaydı taklit et
    monkeypatch.setattr(GlobalHotkey, "register", lambda self: setattr(self, "registered", True) or True)
    monkeypatch.setattr(GlobalHotkey, "unregister", lambda self: setattr(self, "registered", False))
    o = DrawOverlay()
    modes = []
    o.mode_changed.connect(modes.append)
    area = QRect(100, 100, 640, 360)
    o.toggle(area)
    assert o.drawing and o.canvas.geometry() == area and o.toolbar.isVisible()
    assert area.contains(o.toolbar.geometry().center())
    o.toolbar.tool_buttons["arrow"].click()
    assert o.canvas.tool == "arrow"
    o.toolbar.color_buttons[COLORS[1]].click()
    assert o.canvas.color == COLORS[1]
    assert not o.toolbar.undo_btn.isEnabled()
    o.canvas.shapes.append(Shape("pen", COLORS[0], [QPointF(1, 1), QPointF(50, 50)]))
    o.canvas.changed.emit()
    assert o.toolbar.undo_btn.isEnabled()
    assert o.esc.registered and o.esc.text == "Esc"  # çizim kipinde Esc her yerde çalışır
    o.toolbar.done_btn.click()
    assert not o.drawing and not o.toolbar.isVisible() and o.canvas.isVisible()
    assert not o.esc.registered  # kipten çıkınca Esc öbür uygulamalara kalır
    o.toggle(area)
    assert o.drawing
    o.esc.activated.emit()  # sistem genelindeki Esc
    assert not o.drawing and not o.esc.registered
    o.toggle(area)
    o.stop()
    assert not o.esc.registered
    assert o.canvas is None and o.toolbar is None
    assert modes == [True, False, True, False, True, False]


def test_tray_draw_only_while_recording(qapp, tmp_path, monkeypatch):
    from ekran.config import Settings
    from ekran.ui import tray as tray_mod
    from ekran.ui.controller import IDLE, RECORDING, STOPPING

    monkeypatch.setenv("APPDATA", str(tmp_path))
    app = tray_mod.TrayApp(Settings(output_dir=tmp_path))
    try:
        assert app.draw_hotkey.text == "Ctrl+Shift+F8" and app.draw_hotkey in app.hotkeys
        app.toggle_draw()  # boşta: bir şey olmaz
        assert not app.draw.drawing
        app.ctrl.state = RECORDING
        app._capture_area = QRect(0, 0, 800, 600)
        app.bar.draw_btn.click()
        assert app.draw.drawing and app.bar.draw_btn.isChecked()
        app.toggle_draw()
        assert not app.draw.drawing and not app.bar.draw_btn.isChecked()
        app.toggle_draw()
        app._on_state(STOPPING)          # durdururken fare serbest kalır
        assert not app.draw.drawing and app.draw.canvas is not None
        app.ctrl.state = IDLE
        app._on_state(IDLE)              # bitince her şey silinir
        assert app.draw.canvas is None and app._capture_area is None
    finally:
        app.draw.stop()
        app.bar.close()
        app.frame.close()


def test_settings_draw_hotkey(qapp):
    from ekran.config import Settings
    from ekran.ui.settings import SettingsDialog

    dlg = SettingsDialog(Settings(draw_hotkey="Ctrl+Alt+D"))
    assert dlg.hk_draw.value == "Ctrl+Alt+D" and dlg.hk_draw in dlg.hotkey_buttons
    dlg._save()
    assert dlg.result_settings.draw_hotkey == "Ctrl+Alt+D"
    dlg.close()


def test_bare_esc_hotkey_only_when_allowed():
    from ekran.ui.hotkey import parse_hotkey

    assert parse_hotkey("Esc", allow_bare=True) == (0, 0x1B)
    assert parse_hotkey("Ctrl+Escape") == (0x0002, 0x1B)
    with pytest.raises(ValueError):
        parse_hotkey("Esc")  # kalıcı kısayollar değiştiricisiz olamaz
