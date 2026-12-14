"""Dosya adı kalıbı ve kayıt sonrası yeniden adlandırma."""

from __future__ import annotations

from datetime import datetime

import pytest

from ekran import naming
from ekran.config import Settings
from ekran.naming import RenameError, clean_stem, rename_file

T = datetime(2026, 12, 14, 9, 5, 7)


def test_default_template_keeps_old_format():
    assert naming.stem_for(naming.DEFAULT_TEMPLATE, T) == "ekran_2026-12-14_09-05-07"


def test_render_placeholders():
    assert naming.render("{yil}/{ay}/{gun} {saat}", T) == "2026/12/14 09-05-07"
    assert naming.stem_for("toplantı {tarih}", T) == "toplantı 2026-12-14"


@pytest.mark.parametrize("bad", ["", "   ", "{bilinmeyen}", "a{tarih", "...", " . . "])
def test_check_template_rejects(bad):
    assert naming.check_template(bad)


def test_bad_template_falls_back():
    assert naming.stem_for("{yok}", T) == "ekran_2026-12-14_09-05-07"


@pytest.mark.parametrize(("raw", "clean"), [
    ("  Sunum: bölüm 1?  ", "Sunum_ bölüm 1_"),
    ('a/b\\c*d"e<f>g|h', "a_b_c_d_e_f_g_h"),
    ("son nokta...", "son nokta"),
    ("CON", "_CON"),
    ("nul.txt", "_nul.txt"),
    ("çok   boşluk", "çok boşluk"),
])
def test_clean_stem(raw, clean):
    assert clean_stem(raw) == clean


def test_clean_stem_limits_length():
    assert len(clean_stem("x" * 400)) == naming.MAX_STEM


def test_rename_keeps_extension(tmp_path):
    f = tmp_path / "ekran_1.mp4"
    f.write_bytes(b"v")
    new = rename_file(f, "Müşteri demosu")
    assert new == tmp_path / "Müşteri demosu.mp4" and new.read_bytes() == b"v" and not f.exists()
    # kullanıcı uzantıyı da yazarsa çiftlenmez
    assert rename_file(new, "demo.mp4").name == "demo.mp4"


def test_rename_refuses_existing(tmp_path):
    a, b = tmp_path / "a.mp4", tmp_path / "b.mp4"
    a.write_bytes(b"a")
    b.write_bytes(b"b")
    with pytest.raises(RenameError, match="zaten var"):
        rename_file(a, "b")
    assert a.read_bytes() == b"a" and b.read_bytes() == b"b"


def test_rename_case_only_and_same(tmp_path):
    a = tmp_path / "demo.mp4"
    a.write_bytes(b"a")
    assert rename_file(a, "demo") == a
    new = rename_file(a, "Demo")
    assert new.name == "Demo.mp4" and [p.name for p in tmp_path.iterdir()] == ["Demo.mp4"]


@pytest.mark.parametrize("bad", ["", "   ", "...", ".mp4"])
def test_rename_rejects_empty(tmp_path, bad):
    a = tmp_path / "a.mp4"
    a.write_bytes(b"a")
    with pytest.raises(RenameError):
        rename_file(a, bad)


def test_default_output_uses_template_and_is_unique(tmp_path, monkeypatch):
    from ekran.recorder.engine import default_output

    s = Settings(output_dir=tmp_path, name_template="kayıt_{tarih}")
    first = default_output(s)
    assert first.parent == tmp_path and first.name.startswith("kayıt_20") and first.suffix == ".mp4"
    first.write_bytes(b"x")
    assert default_output(s).name == first.stem + "_2.mp4"


def test_settings_name_fields_roundtrip(tmp_path):
    Settings(name_template="demo_{saat}", ask_name=True).save(tmp_path)
    s = Settings.load(tmp_path)
    assert (s.name_template, s.ask_name) == ("demo_{saat}", True)
    (tmp_path / "ayarlar.json").write_text('{"name_template": "{oops}"}', encoding="utf-8")
    assert Settings.load(tmp_path).name_template == naming.DEFAULT_TEMPLATE


# --- arayüz ------------------------------------------------------------------


def _toast(tmp_path, **kw):
    from ekran.ui.notify import DoneToast

    f = tmp_path / "ekran_2026.mp4"
    f.write_bytes(b"video")
    return f, DoneToast(f, 3.0, **kw)


def test_toast_rename_flow(qapp, tmp_path):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    f, t = _toast(tmp_path)
    got = []
    t.renamed.connect(got.append)
    t.show()
    t.start_rename()
    assert t.renaming and t.busy and t.name_edit.text() == "ekran_2026"
    t.name_edit.setText("Sunum <taslak>")
    QTest.keyClick(t.name_edit, Qt.Key_Return)
    new = tmp_path / "Sunum _taslak_.mp4"
    assert got == [new] and t.path == new and new.exists() and not f.exists()
    assert not t.renaming and "Sunum _taslak_.mp4" in t.name_label.text()
    t.close()


def test_toast_rename_conflict_stays_open(qapp, tmp_path):
    f, t = _toast(tmp_path)
    (tmp_path / "var.mp4").write_bytes(b"x")
    t.show()
    t.start_rename()
    t.name_edit.setText("var")
    t._apply_rename()
    assert t.renaming and t.name_status.state == "error" and "zaten var" in t.name_status.text()
    assert t.path == f and f.exists()
    t.close()


def test_toast_rename_escape_cancels(qapp, tmp_path):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    f, t = _toast(tmp_path)
    t.show()
    t.start_rename()
    t.name_edit.setText("başka")
    QTest.keyClick(t.name_edit, Qt.Key_Escape)
    assert not t.renaming and t.path == f and f.exists() and not t.busy
    t.close()


def test_toast_blocks_rename_while_sharing(qapp, tmp_path):
    _f, t = _toast(tmp_path, can_share=True)
    t.show()
    t.set_sharing(10)
    t.start_rename()
    assert not t.renaming and t.name_status.state == "error"
    t.close()


def test_tray_actions_follow_renamed_path(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from ekran.ui import tray as tray_mod

    t = tray_mod.TrayApp(Settings(output_dir=tmp_path, ask_name=True))
    calls = []
    monkeypatch.setattr(t, "make_gif", lambda path, toast: calls.append(path))
    f = tmp_path / "ekran_x.mp4"
    f.write_bytes(b"v")
    toast = t.show_done(f, 2.0)
    assert toast.renaming  # ad sor açık
    toast.name_edit.setText("yeni ad")
    toast._apply_rename()
    toast.gif_requested.emit()
    assert calls == [tmp_path / "yeni ad.mp4"]
    toast.close()
    t.bar.close()
    t.frame.close()


def test_settings_dialog_name_template(qapp, tmp_path):
    from ekran.ui.settings import SettingsDialog

    dlg = SettingsDialog(Settings(output_dir=tmp_path))
    assert dlg.name_preview.text().startswith("Örnek: ekran_")
    dlg.name_template.setText("{yanlis}")
    assert "Bilinmeyen" in dlg.name_preview.text()
    dlg._save()
    assert dlg.result_settings is None and "Bilinmeyen" in dlg.error.text()
    dlg.name_template.setText("demo_{tarih}")
    dlg.ask_name.setChecked(True)
    dlg._save()
    r = dlg.result_settings
    assert (r.name_template, r.ask_name) == ("demo_{tarih}", True)
