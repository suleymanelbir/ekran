"""Tuş ve tıklama gösterimi: tuş adlandırma (gizlilik kuralları) ve göstergeler."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QRect

from ekran.config import Settings
from ekran.ui.inputs import ClickRipple, InputOverlay, KeyCaption, describe, key_name

C, A, ENTER, ESC, SPACE, F5, LEFT = 0x43, 0x41, 0x0D, 0x1B, 0x20, 0x74, 0x25
TR = {0xDB: "ğ", 0xBA: "ş", 0x43: "c"}.get  # Türkçe Q düzeninden birkaç karakter


@pytest.mark.parametrize(("vk", "mods", "mode", "want"), [
    (C, {"Ctrl"}, "shortcuts", "Ctrl + C"),
    (C, {"Ctrl", "Shift"}, "shortcuts", "Ctrl + Shift + C"),
    (F5, set(), "shortcuts", "F5"),
    (ENTER, set(), "shortcuts", "Enter"),
    (ESC, {"Shift"}, "shortcuts", "Shift + Esc"),
    (LEFT, {"Alt"}, "shortcuts", "Alt + ←"),
    (0x09, {"Alt"}, "shortcuts", "Alt + Tab"),
    # yazı: gösterilmez
    (A, set(), "shortcuts", None),
    (A, {"Shift"}, "shortcuts", None),
    (SPACE, set(), "shortcuts", None),
    (0x08, set(), "shortcuts", None),
    # AltGr (@, €…) yazıdır; Windows'un sahte Ctrl'si de yok sayılır
    (0x51, {"AltGr", "Ctrl"}, "shortcuts", None),
    (0x51, {"AltGr", "Ctrl"}, "all", "Q"),
    # tüm tuşlar
    (A, set(), "all", "A"),
    (A, {"Shift"}, "all", "Shift + A"),
    (SPACE, set(), "all", "Boşluk"),
    # kapalı ya da yalnız değiştirici
    (C, {"Ctrl"}, "off", None),
    (0xA2, {"Ctrl"}, "all", None),
])
def test_describe(vk, mods, mode, want):
    assert describe(vk, mods, mode) == want


def test_keyboard_layout_letters():
    assert key_name(0xDB, TR) == "Ğ"
    assert describe(0xBA, {"Ctrl"}, "shortcuts", TR) == "Ctrl + Ş"
    assert key_name(0x07) is None  # tanımsız tuş


def test_settings_keys_roundtrip(tmp_path):
    Settings(show_keys="all", show_clicks=True).save(tmp_path)
    s = Settings.load(tmp_path)
    assert (s.show_keys, s.show_clicks) == ("all", True)
    (tmp_path / "ayarlar.json").write_text('{"show_keys": "hepsi"}', encoding="utf-8")
    assert Settings.load(tmp_path).show_keys == "off"


def test_caption_counts_repeats_and_places_in_area(qapp):
    cap = KeyCaption()
    area = QRect(100, 100, 800, 600)
    cap.show_key("Ctrl + C", area)
    cap.show_key("Ctrl + C", area)
    assert cap.label() == "Ctrl + C  ×2"
    g = cap.geometry()
    assert area.contains(g) and abs(g.center().x() - area.center().x()) <= 1
    assert g.bottom() > area.center().y()  # alt yarıda
    cap.show_key("Ctrl + V", area)
    assert cap.label() == "Ctrl + V"
    cap.close()


def test_ripple_plays_and_hides(qapp, wait_until):
    from PySide6.QtCore import QPoint

    r = ClickRipple()
    r.play(QPoint(500, 400), "right")
    assert r.isVisible() and r.geometry().center().x() in (499, 500)
    assert wait_until(lambda: not r.isVisible(), timeout=3)
    r.close()


def test_overlay_routes_events(qapp):
    ov = InputOverlay()
    ov.area = QRect(0, 0, 1280, 720)
    ov.on_key("Ctrl + S")
    assert ov.caption.isVisible() and ov.caption.text == "Ctrl + S"
    ov.on_click(300, 200, "left")
    assert ov.ripples[0].isVisible()
    ov.stop()
    assert not ov.caption.isVisible() and not ov.ripples[0].isVisible()
    assert ov.start(QRect(0, 0, 10, 10), "off", False) is False
    ov.close()


def test_settings_dialog_key_options(qapp, tmp_path):
    from ekran.ui.settings import SettingsDialog

    dlg = SettingsDialog(Settings(output_dir=tmp_path))
    assert dlg.show_keys.currentData() == "off" and dlg.key_hint.isHidden()
    dlg.show_keys.setCurrentIndex(dlg.show_keys.findData("all"))
    assert "parolalar" in dlg.key_hint.text()
    dlg.show_clicks.setChecked(True)
    dlg._save()
    assert (dlg.result_settings.show_keys, dlg.result_settings.show_clicks) == ("all", True)
