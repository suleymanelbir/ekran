"""Kayıt sonrası dönüştürmeler: gerçek FFmpeg ile küçük test videoları üzerinde."""

from __future__ import annotations

import subprocess

import pytest

from ekran import convert
from ekran.convert import Box
from ekran.ffmpeg import FFmpegNotFound, find_ffmpeg

try:
    FFMPEG = find_ffmpeg()
except FFmpegNotFound:
    FFMPEG = None

needs_ffmpeg = pytest.mark.skipif(FFMPEG is None, reason="FFmpeg yok")


@pytest.fixture(scope="module")
def clip(tmp_path_factory):
    """2 sn, 1280x720, 30 fps renkli test deseni (H.264)."""
    if FFMPEG is None:
        pytest.skip("FFmpeg yok")
    path = tmp_path_factory.mktemp("klip") / "ekran_test.mp4"
    subprocess.run(
        [str(FFMPEG), "-hide_banner", "-loglevel", "error", "-y",
         "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=2",
         "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(path)],
        check=True,
    )
    return path


@needs_ffmpeg
def test_probe(clip):
    info = convert.probe(clip)
    assert info.width == 1280 and info.height == 720
    assert info.duration == pytest.approx(2.0, abs=0.1)


@needs_ffmpeg
def test_make_gif(clip):
    seen = []
    gif = convert.make_gif(clip, fps=10, max_width=640, progress=seen.append)
    assert gif == clip.with_suffix(".gif")
    assert gif.read_bytes()[:6] == b"GIF89a"
    info = convert.probe(gif)
    assert (info.width, info.height) == (640, 360)
    assert seen[-1] == 100 and seen == sorted(seen)
    # ikinci kez: üstüne yazmaz
    assert convert.make_gif(clip, fps=5, max_width=320).name == "ekran_test_2.gif"


@needs_ffmpeg
def test_gif_does_not_upscale(clip, tmp_path):
    gif = convert.make_gif(clip, tmp_path / "k.gif", fps=5, max_width=4000)
    assert convert.probe(gif).width == 1280


def test_make_gif_missing_file(tmp_path):
    with pytest.raises(convert.ConvertError, match="bulunamadı"):
        convert.make_gif(tmp_path / "yok.mp4")


@needs_ffmpeg
def test_ffmpeg_error_is_reported(tmp_path):
    bad = tmp_path / "bozuk.mp4"
    bad.write_bytes(b"bu bir video degil")
    with pytest.raises(convert.ConvertError):
        convert.make_gif(bad)


def test_unique_path(tmp_path):
    a = tmp_path / "x.gif"
    assert convert.unique_path(a) == a
    a.write_bytes(b"")
    (tmp_path / "x_2.gif").write_bytes(b"")
    assert convert.unique_path(a).name == "x_3.gif"


@needs_ffmpeg
def test_toast_gif_flow(qapp, clip, tmp_path, monkeypatch, wait_until):
    from ekran.config import Settings
    from ekran.recorder import CapturePlan, RecordResult
    from ekran.ui import tray as tray_mod

    monkeypatch.setenv("APPDATA", str(tmp_path))
    app = tray_mod.TrayApp(Settings(output_dir=tmp_path))
    plan = CapturePlan(backend="gdigrab", encoder="libx264", fps=15)
    src = tmp_path / "kayit.mp4"
    src.write_bytes(clip.read_bytes())
    app._on_finished(RecordResult(src, 0, 2.0, 30, 0, 0, plan, ""))
    toast = app._toast
    assert toast.share_btn.isHidden()  # paylaşım kapalı
    toast.gif_btn.click()
    assert wait_until(lambda: toast.gif_path is not None, timeout=30)
    assert toast.gif_path == tmp_path / "kayit.gif" and toast.gif_status.state == "ok"
    assert not app._jobs
    toast.close()
    app.bar.close()
    app.frame.close()


# --- bulanıklaştırma -------------------------------------------------------



def test_box_clamp():
    assert Box(1270, 700, 50, 50).clamp(1280, 720) == Box(1270, 700, 10, 20)
    assert Box(1274, 700, 50, 50).clamp(1280, 720) is None  # 6 px kaldı
    assert Box(1261, 701, 50, 50).clamp(1280, 720) == Box(1260, 700, 20, 20)
    assert Box(-5, 3, 101, 51).clamp(1280, 720) == Box(0, 2, 96, 52)
    assert Box(10, 10, 5, 100).clamp(1280, 720) is None


def test_blur_filter_shapes():
    f = convert.blur_filter([Box(0, 0, 100, 50), Box(200, 200, 64, 64)], "blur")
    assert f.startswith("[0:v]split=3[base][c0][c1]")
    assert f.endswith("[o0][g1]overlay=200:200[v]")
    assert "drawbox" in convert.blur_filter([Box(0, 0, 10, 10)], "black")
    assert "flags=neighbor" in convert.blur_filter([Box(0, 0, 64, 64)], "pixel")
    with pytest.raises(ValueError):
        convert.blur_filter([], "blur")
    with pytest.raises(ValueError):
        convert.blur_filter([Box(0, 0, 10, 10)], "sihir")


def _frame(path, t=1.0):
    from PySide6.QtGui import QImage

    img = QImage()
    img.loadFromData(convert.extract_frame(path, t), "PNG")
    return img


def _diff(a, b, rect):
    x0, y0, w, h = rect
    total = 0
    for y in range(y0, y0 + h, 7):
        for x in range(x0, x0 + w, 7):
            pa, pb = a.pixelColor(x, y), b.pixelColor(x, y)
            total += abs(pa.red() - pb.red()) + abs(pa.green() - pb.green()) + abs(pa.blue() - pb.blue())
    return total / ((w // 7 + 1) * (h // 7 + 1))


@needs_ffmpeg
@pytest.mark.parametrize("mode", convert.BLUR_MODES)
def test_blur_video_changes_only_boxes(qapp, clip, tmp_path, mode):
    out = convert.blur_video(clip, [Box(640, 360, 400, 300)], mode, tmp_path / f"{mode}.mp4")
    info = convert.probe(out)
    assert (info.width, info.height) == (1280, 720)
    a, b = _frame(clip), _frame(out)
    inside = _diff(a, b, (700, 420, 280, 180))
    outside = _diff(a, b, (40, 40, 500, 250))
    assert inside > 25, inside
    assert outside < 8, outside


@needs_ffmpeg
def test_blur_default_name_and_errors(clip):
    out = convert.blur_video(clip, [Box(0, 0, 64, 64)], "black")
    assert out.name == "ekran_test_gizli.mp4"
    with pytest.raises(convert.ConvertError, match="Gizlenecek alan yok"):
        convert.blur_video(clip, [Box(5000, 5000, 64, 64)])
    out.unlink()


@needs_ffmpeg
def test_blur_dialog_draw_move_delete_save(qapp, clip, tmp_path, wait_until):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from ekran.ui.blur import BlurDialog, preview_point

    src = tmp_path / "kayit.mp4"
    src.write_bytes(clip.read_bytes())
    dlg = BlurDialog(src)
    dlg.show()
    c = dlg.canvas
    assert wait_until(lambda: c.frame is not None, timeout=15)
    assert not dlg.save_btn.isEnabled()
    QTest.mousePress(c, Qt.LeftButton, pos=preview_point(c, 100, 100))
    QTest.mouseMove(c, preview_point(c, 300, 250))
    QTest.mouseRelease(c, Qt.LeftButton, pos=preview_point(c, 300, 250))
    assert len(c.boxes) == 1 and dlg.save_btn.isEnabled()
    b = c.boxes[0]
    assert abs(b.x - 100) < 4 and abs(b.width - 200) < 4
    # taşı
    QTest.mousePress(c, Qt.LeftButton, pos=preview_point(c, 200, 200))
    QTest.mouseMove(c, preview_point(c, 400, 300))
    QTest.mouseRelease(c, Qt.LeftButton, pos=preview_point(c, 400, 300))
    assert abs(c.boxes[0].x - 300) < 5
    # ikinci kutu, sonra Delete ile sil
    QTest.mousePress(c, Qt.LeftButton, pos=preview_point(c, 800, 400))
    QTest.mouseMove(c, preview_point(c, 900, 500))
    QTest.mouseRelease(c, Qt.LeftButton, pos=preview_point(c, 900, 500))
    assert len(c.boxes) == 2
    QTest.keyClick(c, Qt.Key_Delete)
    assert len(c.boxes) == 1
    # çok küçük kutu eklenmez
    QTest.mousePress(c, Qt.LeftButton, pos=preview_point(c, 1000, 600))
    QTest.mouseRelease(c, Qt.LeftButton, pos=preview_point(c, 1002, 601))
    assert len(c.boxes) == 1
    dlg.set_mode("pixel")
    got = []
    dlg.produced.connect(lambda out, dur: got.append(out))
    dlg.save()
    assert wait_until(lambda: got, timeout=30)
    assert got[0] == tmp_path / "kayit_gizli.mp4" and src.exists()


# --- zamanlı kutular ve boyutlandırma ---------------------------------------------


def test_timed_box_filter_and_clamp():
    b = Box(0, 0, 100, 50, 1.5, 3.25)
    assert b.timed and b.active_at(2) and not b.active_at(1) and not b.active_at(4)
    assert b.clamp(1280, 720) == b  # zaman korunur
    f = convert.blur_filter([b, Box(200, 200, 64, 64)], "blur")
    assert "overlay=0:0:enable='between(t,1.500,3.250)'[o0]" in f
    assert f.endswith("overlay=200:200[v]")  # zamansız kutu hep açık
    only_end = convert.blur_filter([Box(0, 0, 10, 10, None, 2.0)], "black")
    assert "t=fill:enable='between(t,0.000,2.000)'" in only_end
    assert not Box(0, 0, 10, 10).timed


@needs_ffmpeg
def test_timed_blur_only_in_range(qapp, clip, tmp_path):
    out = convert.blur_video(clip, [Box(640, 360, 400, 300, None, 1.0)], "black", tmp_path / "z.mp4")
    rect = (700, 420, 280, 180)
    # siyah kutu yüzlerce birim fark eder; yeniden kodlama gürültüsü ~10
    assert _diff(_frame(clip, 0.5), _frame(out, 0.5), rect) > 100  # aralıkta: siyah
    assert _diff(_frame(clip, 1.5), _frame(out, 1.5), rect) < 25   # sonrasında: olduğu gibi


def test_resize_box_handles():
    from ekran.ui.blur import resize_box

    b = Box(100, 100, 200, 100, 1.0, 2.0)
    assert resize_box(b, "se", 400, 300, 1280, 720) == Box(100, 100, 300, 200, 1.0, 2.0)
    assert resize_box(b, "nw", 50, 40, 1280, 720) == Box(50, 40, 250, 160, 1.0, 2.0)
    assert resize_box(b, "e", 350, 999, 1280, 720) == Box(100, 100, 250, 100, 1.0, 2.0)  # yalnız sağ
    assert resize_box(b, "n", 0, 20, 1280, 720) == Box(100, 20, 200, 180, 1.0, 2.0)      # yalnız üst
    # karşı kenarı geçemez, en küçük boy korunur; video dışına taşmaz
    small = resize_box(b, "w", 900, 100, 1280, 720)
    assert small.x + small.width == 300 and small.width == convert.MIN_BOX
    assert resize_box(b, "se", 5000, 5000, 1280, 720) == Box(100, 100, 1180, 620, 1.0, 2.0)


@needs_ffmpeg
def test_blur_dialog_resize_and_time_range(qapp, clip, tmp_path, wait_until):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from ekran.ui.blur import BlurDialog, preview_point

    src = tmp_path / "zaman.mp4"
    src.write_bytes(clip.read_bytes())
    dlg = BlurDialog(src)
    dlg.show()
    c = dlg.canvas
    assert wait_until(lambda: c.frame is not None, timeout=15)
    assert not dlg.from_btn.isEnabled()  # seçili kutu yok
    QTest.mousePress(c, Qt.LeftButton, pos=preview_point(c, 100, 100))
    QTest.mouseMove(c, preview_point(c, 300, 300))
    QTest.mouseRelease(c, Qt.LeftButton, pos=preview_point(c, 300, 300))
    assert c.selected == 0 and dlg.from_btn.isEnabled() and not dlg.whole_btn.isEnabled()
    assert "tamamı" in dlg.range_label.text()
    # sağ alt tutamaçla büyüt
    QTest.mousePress(c, Qt.LeftButton, pos=preview_point(c, 300, 300))
    QTest.mouseMove(c, preview_point(c, 500, 400))
    QTest.mouseRelease(c, Qt.LeftButton, pos=preview_point(c, 500, 400))
    b = c.boxes[0]
    assert len(c.boxes) == 1 and abs(b.x - 100) < 4 and abs(b.width - 400) < 6 and abs(b.height - 300) < 6
    # zaman: 0,5 sn'den 1,2 sn'ye
    dlg.slider.setValue(5)
    dlg.from_btn.click()
    dlg.slider.setValue(12)
    dlg.to_btn.click()
    assert (c.boxes[0].start, c.boxes[0].end) == (0.5, 1.2)
    assert "0:00.5 – 0:01.2" in dlg.range_label.text() and dlg.whole_btn.isEnabled()
    assert c.boxes[0].active_at(c.time)
    dlg.slider.setValue(15)
    assert not c.boxes[0].active_at(c.time)  # bu karede soluk gösterilir
    # başlangıç bitişi geçerse bitiş kalkar
    dlg.slider.setValue(18)
    dlg.from_btn.click()
    assert (c.boxes[0].start, c.boxes[0].end) == (1.8, None)
    dlg.whole_btn.click()
    assert not c.boxes[0].timed
    dlg.close()
