"""Rehber: kayıt sırasında adım toplama ve videodan adım adım rehber üretme."""

from __future__ import annotations

import json
import subprocess

import pytest

from ekran import guide, steps
from ekran.convert import ConvertError
from ekran.ffmpeg import FFmpegNotFound, find_ffmpeg
from ekran.steps import StepEvent, StepLog

try:
    FFMPEG = find_ffmpeg()
except FFmpegNotFound:
    FFMPEG = None

needs_ffmpeg = pytest.mark.skipif(FFMPEG is None, reason="FFmpeg yok")


class Clock:
    def __init__(self):
        self.now: float | None = 0.0

    def __call__(self):
        return self.now


# --- adım toplama ------------------------------------------------------------


def test_click_position_is_relative_to_area():
    clock = Clock()
    log = StepLog(clock, area=(100, 50, 800, 400), title=lambda: "Ayarlar")
    clock.now = 1.25
    ev = log.add_click(500, 250, "left")
    assert ev == StepEvent(1.25, "click", button="left", x=0.5, y=0.5, window="Ayarlar")
    # yakalanan alanın dışı videoda görünmez: adım değil
    assert log.add_click(50, 60, "left") is None
    assert len(log.events) == 1


def test_paused_events_are_dropped():
    clock = Clock()
    log = StepLog(clock)
    clock.now = None
    assert log.add_click(1, 1, "left") is None
    assert log.add_key("Ctrl + S") is None
    assert log.events == []


@pytest.mark.parametrize(("text", "kept"), [
    ("Ctrl + S", True), ("Alt + Tab", True), ("Win + D", True), ("Ctrl + Shift + T", True),
    ("Enter", True), ("Esc", True), ("F5", True),
    # düz yazı (parola dahil) hiçbir zaman kaydedilmez
    ("A", False), ("Shift + A", False), ("7", False), ("Boşluk", False), ("⌫", False), ("←", False),
])
def test_only_shortcuts_are_steps(text, kept):
    log = StepLog(Clock())
    assert (log.add_key(text) is not None) is kept


def test_save_load_and_follow_rename(tmp_path):
    video = tmp_path / "kayit.mp4"
    log = StepLog(Clock())
    assert log.save(video) is None  # olay yoksa dosya da yok
    log.add_click(3, 4, "right")
    log.add_key("Ctrl + C")
    side = log.save(video)
    assert side == tmp_path / "kayit.steps.json"
    data = json.loads(side.read_text(encoding="utf-8"))
    assert data["schema"] == steps.SCHEMA and data["video"] == "kayit.mp4"
    assert steps.load(side) == log.events

    new = tmp_path / "kurulum.mp4"
    steps.follow_rename(video, new)
    assert not side.exists() and steps.sidecar(new).exists()


def test_load_rejects_unknown_schema(tmp_path):
    p = tmp_path / "x.steps.json"
    p.write_text('{"schema": 99, "events": []}', encoding="utf-8")
    with pytest.raises(ValueError):
        steps.load(p)


# --- adım planı ----------------------------------------------------------------


def test_plan_merges_double_clicks_and_repeated_keys():
    ev = [
        StepEvent(1.0, "click", "left", 0.5, 0.5),
        StepEvent(1.2, "click", "left", 0.505, 0.5),   # çift tıklama
        StepEvent(2.0, "click", "left", 0.5, 0.5),     # ayrı tıklama (geç)
        StepEvent(2.3, "click", "left", 0.9, 0.9),     # ayrı tıklama (uzak)
        StepEvent(3.0, "click", "right", 0.1, 0.1),
        StepEvent(4.0, "key", key="Tab"),
        StepEvent(4.1, "key", key="Tab"),
        StepEvent(4.2, "key", key="Tab"),
        StepEvent(5.0, "key", key="Ctrl + S"),
    ]
    plan = guide.plan_steps(ev)
    assert [s.kind for s in plan] == ["double", "click", "click", "right", "key", "key"]
    assert plan[4].count == 3
    assert [guide.step_title(s) for s in plan[3:]] == [
        "Sağ tıkla", "Tab tuşuna bas ×3", "Ctrl + S tuşlarına bas"]


# --- rehber üretimi --------------------------------------------------------------


@pytest.fixture(scope="module")
def blue_clip(tmp_path_factory):
    """2 sn, 640x360 düz mavi video."""
    if FFMPEG is None:
        pytest.skip("FFmpeg yok")
    path = tmp_path_factory.mktemp("rehber") / "kurulum.mp4"
    subprocess.run(
        [str(FFMPEG), "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
         "-i", "color=c=0x2060c0:size=640x360:rate=15:duration=2",
         "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(path)],
        check=True,
    )
    return path


def _write_steps(video, events):
    log = StepLog(Clock())
    log.events = list(events)
    return log.save(video)


@needs_ffmpeg
def test_build_guide(qapp, blue_clip):
    from PySide6.QtGui import QColor, QImage

    _write_steps(blue_clip, [
        StepEvent(0.5, "click", "left", 0.25, 0.5, window="Ayarlar <Genel>"),
        StepEvent(1.0, "key", key="Ctrl + S", window="Ayarlar"),
        StepEvent(9.0, "click", "left", 0.5, 0.5),  # videonun sonundan sonra: atılır
    ])
    index = guide.build_guide(blue_clip)
    out = index.parent
    assert out == blue_clip.with_name("kurulum_rehber")
    assert sorted(p.name for p in out.glob("adim-*.jpg")) == ["adim-01.jpg", "adim-02.jpg"]

    page = index.read_text(encoding="utf-8")
    assert "2 adım" in page and "Tıkla" in page and "Ctrl + S tuşlarına bas" in page
    assert "Ayarlar &lt;Genel&gt;" in page          # pencere adı kaçışlı
    assert 'src="../kurulum.mp4"' in page and "seek(0.50)" in page
    md = (out / "rehber.md").read_text(encoding="utf-8")
    assert "## 1. Tıkla" in md and "![2](adim-02.jpg)" in md

    # tıklanan yerde kırmızı halka, uzakta video olduğu gibi (mavi)
    img = QImage(str(out / "adim-01.jpg"))
    assert (img.width(), img.height()) == (640, 360)
    ring = QColor(img.pixel(160 - 26, 180))     # halkanın sol kenarı
    far = QColor(img.pixel(500, 60))
    assert ring.red() > 180 and ring.blue() < 120
    assert far.blue() > 150 and far.red() < 80
    # kısayol adımında işaret yok
    plain = QImage(str(out / "adim-02.jpg"))
    assert QColor(plain.pixel(160 - 26, 180)).red() < 80


@needs_ffmpeg
def test_build_guide_without_steps(tmp_path, blue_clip):
    video = tmp_path / "bos.mp4"
    video.write_bytes(blue_clip.read_bytes())
    with pytest.raises(ConvertError, match="adım bilgisi yok"):
        guide.build_guide(video)
    _write_steps(video, [StepEvent(5.0, "click", "left", 0.5, 0.5)])  # hepsi videodan sonra
    with pytest.raises(ConvertError, match="tıklama ya da kısayol yok"):
        guide.build_guide(video)


@needs_ffmpeg
def test_cli_guide(tmp_path, blue_clip, capsys):
    from ekran.cli import main

    video = tmp_path / "cli.mp4"
    video.write_bytes(blue_clip.read_bytes())
    _write_steps(video, [StepEvent(0.2, "click", "left", 0.5, 0.5)])
    assert main(["guide", str(video), "-o", str(tmp_path / "out")]) == 0
    assert (tmp_path / "out" / "index.html").exists()
    assert main(["guide", str(tmp_path / "yok.mp4")]) == 1


# --- arayüz -------------------------------------------------------------------------


def test_overlay_feeds_steps_without_display(qapp):
    from ekran.ui.inputs import InputOverlay

    o = InputOverlay()
    clock = Clock()
    clock.now = 2.0
    log = StepLog(clock)
    o.start(o.area, "off", False, log)  # gösterim kapalı, yalnız adımlar
    try:
        o.on_click(10, 20, "left")
        o.on_key("Ctrl + Z")
        o.on_key("a")
        assert [e.kind for e in log.events] == ["click", "key"]
        assert all(r.isHidden() for r in o.ripples) and o.caption.isHidden()
    finally:
        o.close()


@needs_ffmpeg
def test_toast_guide_flow(qapp, blue_clip, tmp_path, monkeypatch, wait_until):
    from ekran.config import Settings
    from ekran.recorder import CapturePlan, RecordResult
    from ekran.ui import notify
    from ekran.ui import tray as tray_mod

    opened = []
    monkeypatch.setattr(notify, "open_file", opened.append)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    app = tray_mod.TrayApp(Settings(output_dir=tmp_path, record_steps=True))
    plan = CapturePlan(backend="gdigrab", encoder="libx264", fps=15)
    src = tmp_path / "kayit.mp4"
    src.write_bytes(blue_clip.read_bytes())

    # kayıt sırasında toplanan adımlar bitişte videonun yanına yazılır
    clock = Clock()
    clock.now = 0.4
    app._steps = StepLog(clock)
    app._steps.add_click(5, 5, "left")
    app._on_finished(RecordResult(src, 0, 2.0, 30, 0, 0, plan, ""))
    assert steps.sidecar(src).exists() and app._steps is None
    toast = app._toast
    assert not toast.guide_btn.isHidden()
    toast.guide_btn.click()
    # görüntüler çıkınca düzenleme penceresi açılır; "Rehberi oluştur" ile sayfa yazılır
    assert wait_until(lambda: app._guide_editors, timeout=30)
    app._guide_editors[0].ok_btn.click()
    assert wait_until(lambda: toast.guide_path is not None, timeout=10)
    assert toast.guide_path == tmp_path / "kayit_rehber" / "index.html"
    assert opened == [toast.guide_path] and toast.guide_status.state == "ok"
    toast.guide_btn.click()  # ikinci basış: yeniden üretmez, açar
    assert opened == [toast.guide_path] * 2 and not app._jobs
    toast.close()

    # adım dosyası olmayan kayıtta düğme yok
    other = tmp_path / "diger.mp4"
    other.write_bytes(b"")
    t2 = notify.DoneToast(other, 1.0)
    assert t2.guide_btn.isHidden()
    t2.close()
    app.bar.close()
    app.frame.close()


# --- tıklanan öğenin adı ------------------------------------------------------------


def test_element_name_cleanup():
    from ekran import a11y

    assert a11y.pick("  Kaydet\n ", 0x2B) == a11y.Element("Kaydet", "button")
    assert a11y.pick("Dosya", 0x0C).role == "menuitem"
    assert a11y.pick("", 0x2B) is None and a11y.pick(None, None) is None
    assert a11y.pick("x" * 200, 0x2B) is None            # metin alanının tamamı gibi
    assert a11y.pick("Uzun bir bölme başlığı " * 3, 0x10) is None  # türü bilinmeyen uzun ad
    assert a11y.pick("Ayarlar", 0x10) == a11y.Element("Ayarlar", "")
    assert len(a11y.pick("y" * 80, 0x2B).name) == a11y.MAX_NAME


def test_step_titles_with_element_names():
    from ekran.guide import Step, step_title

    assert step_title(Step(1, "click", name="Kaydet", role="button")) == "“Kaydet” düğmesine tıkla"
    assert step_title(Step(1, "double", name="rapor.pdf", role="listitem")) == "“rapor.pdf” öğesine çift tıkla"
    assert step_title(Step(1, "right", name="Masaüstü", role="")) == "“Masaüstü” öğesine sağ tıkla"
    assert step_title(Step(1, "click", name="Genel", role="tab")) == "“Genel” sekmesine tıkla"
    assert step_title(Step(1, "click")) == "Tıkla"


def test_step_titles_english(monkeypatch):
    from ekran import i18n
    from ekran.guide import Step, step_title

    monkeypatch.setattr(i18n, "_lang", "en", raising=False)
    monkeypatch.setattr(i18n, "language", lambda: "en")
    assert step_title(Step(1, "click", name="Save", role="button")) == "Click the “Save” button"
    assert step_title(Step(1, "click", name="Desktop", role="")) == "Click “Desktop”"


def test_names_are_filled_in_background():
    import threading

    from ekran.a11y import Element

    seen = []
    gate = threading.Event()

    def describe(x, y):
        gate.wait(2)
        seen.append(threading.current_thread() is not threading.main_thread())
        return Element("Kaydet", "button") if x < 100 else None

    log = StepLog(Clock(), describe=describe)
    a = log.add_click(10, 10, "left")
    b = log.add_click(500, 10, "left")
    assert a.name == ""        # tıklama beklemeden kaydedildi
    gate.set()
    log.finish()
    assert (a.name, a.role) == ("Kaydet", "button") and b.name == ""
    assert seen == [True, True]


def test_plan_keeps_element_names():
    plan = guide.plan_steps([StepEvent(1.0, "click", "left", 0.5, 0.5, name="Kaydet", role="button")])
    assert (plan[0].name, plan[0].role) == ("Kaydet", "button")


# --- düzenleme penceresi ----------------------------------------------------------


@needs_ffmpeg
def test_guide_editor_edits_draft(qapp, blue_clip):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from ekran.ui.guide_editor import GuideEditor

    _write_steps(blue_clip, [
        StepEvent(0.3, "click", "left", 0.2, 0.2, name="Dosya", role="menuitem"),
        StepEvent(0.8, "click", "left", 0.5, 0.5, name="Kaydet", role="button"),
        StepEvent(1.2, "key", key="Ctrl + S"),
    ])
    draft = guide.prepare_guide(blue_clip)
    assert [s.image for s in draft.steps] == ["adim-01.jpg", "adim-02.jpg", "adim-03.jpg"]
    ed = GuideEditor(draft)
    assert ed.list.count() == 3 and ed.list.item(0).text().startswith("1. “Dosya” menü öğesine tıkla")

    # 2. adımı düzenle ve başa al, 3. adımı sil
    ed.list.setCurrentRow(1)
    ed.step_title.setText("")
    QTest.keyClicks(ed.step_title, "Kaydet'e bas")
    ed.step_note.setPlainText("Değişiklikler buluta gider.")
    ed.up_btn.click()
    assert ed.list.currentRow() == 0 and ed.list.item(0).text().startswith("1. Kaydet'e bas")
    ed.list.setCurrentRow(2)
    ed.list.setFocus()
    QTest.keyClick(ed.list, Qt.Key_Delete)
    assert ed.list.count() == 2
    ed.title_edit.setText("Belge kaydetme")
    ed.ok_btn.click()

    index = guide.write_guide(draft)
    out = index.parent
    assert sorted(p.name for p in out.glob("adim-*.jpg")) == ["adim-01.jpg", "adim-02.jpg"]  # silinenin görüntüsü gider
    page = index.read_text(encoding="utf-8")
    assert "<title>Belge kaydetme" in page or "Belge kaydetme</h1>" in page
    assert page.index("Kaydet&#x27;e bas") < page.index("“Dosya” menü öğesine tıkla")
    assert "Değişiklikler buluta gider." in page and "Ctrl + S" not in page
    md = (out / "rehber.md").read_text(encoding="utf-8")
    assert md.startswith("# Belge kaydetme") and "## 1. Kaydet'e bas" in md and "Değişiklikler buluta gider." in md


def test_write_guide_needs_steps(tmp_path):
    draft = guide.GuideDraft(tmp_path / "v.mp4", tmp_path, "x", [])
    with pytest.raises(guide.ConvertError):
        guide.write_guide(draft)
