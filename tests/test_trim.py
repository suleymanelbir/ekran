"""Kırpma: FFmpeg komutu, aralık denetimi, zaman çubuğu, pencere ve karttaki düğme."""

from __future__ import annotations

import subprocess

import pytest

from ekran import convert
from ekran.cli import parse_time
from ekran.ffmpeg import FFmpegNotFound, find_ffmpeg

try:
    FFMPEG = find_ffmpeg()
except FFmpegNotFound:
    FFMPEG = None
needs_ffmpeg = pytest.mark.skipif(FFMPEG is None, reason="FFmpeg yok")


@pytest.fixture(scope="module")
def clip(tmp_path_factory):
    """4 sn, 320x180, 30 fps, sesli test videosu."""
    if FFMPEG is None:
        pytest.skip("FFmpeg yok")
    path = tmp_path_factory.mktemp("kirp") / "kayit.mp4"
    subprocess.run(
        [str(FFMPEG), "-hide_banner", "-loglevel", "error", "-y",
         "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=30:duration=4",
         "-f", "lavfi", "-i", "sine=f=440:duration=4",
         "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-shortest", str(path)],
        check=True,
    )
    return path


def test_trim_command_seeks_input_and_keeps_audio():
    cmd = convert.trim_command(convert.Path("a.mp4"), convert.Path("b.mp4"), 1.25, 3.5, crf=23)
    assert cmd[:6] == ["-ss", "1.250", "-to", "3.500", "-i", "a.mp4"]
    assert "0:a?" in cmd and cmd[cmd.index("-crf") + 1] == "23"


@pytest.mark.parametrize(("start", "end", "dur", "ok"), [
    (0.0, 2.0, 4.0, (0.0, 2.0)),
    (-1.0, 9.0, 4.0, None),           # tamamı seçili → hata
    (1.0, 9.0, 4.0, (1.0, 4.0)),      # sona sığdırılır
    (2.0, 2.3, 4.0, None),            # çok kısa
    (3.8, 9.0, 4.0, None),            # sığdırınca çok kısa
])
def test_check_trim(start, end, dur, ok):
    if ok is None:
        with pytest.raises(convert.ConvertError):
            convert.check_trim(start, end, dur)
    else:
        assert convert.check_trim(start, end, dur) == ok


@needs_ffmpeg
def test_trim_video_length_and_name(clip):
    out = convert.trim_video(clip, 1.0, 3.0)
    assert out.name == "kayit_kirpik.mp4"
    info = convert.probe(out)
    assert abs(info.duration - 2.0) < 0.1
    streams = subprocess.run([str(FFMPEG), "-hide_banner", "-i", str(out)],
                             capture_output=True, text=True, check=False).stderr
    assert "Audio: aac" in streams  # ses korunur
    again = convert.trim_video(clip, 0.5, 2.0)
    assert again.name == "kayit_kirpik_2.mp4"  # üzerine yazmaz
    out.unlink()
    again.unlink()


@pytest.mark.parametrize(("text", "sec"), [("90", 90), ("1:30", 90), ("1:30.5", 90.5), ("0:01:30", 90)])
def test_parse_time(text, sec):
    assert parse_time(text) == sec


@pytest.mark.parametrize("bad", ["", "a", "1::2", "-5", "1:2:3:4"])
def test_parse_time_rejects(bad):
    import argparse

    with pytest.raises(argparse.ArgumentTypeError):
        parse_time(bad)


# --- arayüz ------------------------------------------------------------------


def test_range_bar_handles_keep_gap(qapp):
    from ekran.ui.trim import RangeBar

    bar = RangeBar(100, 5)
    bar.resize(424, 34)
    bar.move_handle(0, 98)
    assert (bar.start, bar.end) == (95, 100)  # başlangıç bitişi itemez
    bar.move_handle(1, 0)
    assert (bar.start, bar.end) == (95, 100)
    bar.move_handle(0, 10)
    bar.move_handle(1, 50)
    assert (bar.start, bar.end) == (10, 50)


def test_range_bar_mouse_and_keys(qapp):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    from ekran.ui.trim import RangeBar

    bar = RangeBar(100, 5)
    bar.resize(424, 34)
    bar.show()
    QTest.mouseClick(bar, Qt.LeftButton, pos=QPoint(12 + 100, 17))  # %25 → başlangıç
    assert bar.start == 25 and bar.active == 0
    QTest.mouseClick(bar, Qt.LeftButton, pos=QPoint(12 + 300, 17))  # %75 → bitiş
    assert bar.end == 75 and bar.active == 1
    QTest.keyClick(bar, Qt.Key_Left)
    assert bar.end == 74
    QTest.keyClick(bar, Qt.Key_Left, Qt.ShiftModifier)
    assert bar.end == 64
    bar.close()


@needs_ffmpeg
def test_trim_dialog_saves(qapp, clip, wait_until):
    from ekran.ui.trim import TrimDialog

    dlg = TrimDialog(clip)
    got = []
    dlg.produced.connect(lambda out, dur: got.append((out, dur)))
    assert dlg.whole and not dlg.save_btn.isEnabled()
    dlg.bar.move_handle(0, 10)   # 1,0 sn
    dlg.bar.move_handle(1, 30)   # 3,0 sn
    assert dlg.save_btn.isEnabled() and "Kalan 00:02.0" in dlg.length_label.text()
    dlg.save()
    assert wait_until(lambda: got, timeout=30)
    out, dur = got[0]
    assert out.exists() and dur == pytest.approx(2.0) and clip.exists()
    out.unlink()


@needs_ffmpeg
def test_trim_dialog_end_handle_keeps_full_duration(qapp, clip):
    from ekran.ui.trim import TrimDialog

    dlg = TrimDialog(clip)
    dlg.bar.move_handle(0, 5)
    assert dlg.end == dlg.duration  # sondaki tutamaç gerçek süreyi kullanır
    dlg.close()


def test_toast_has_trim_button(qapp, tmp_path):
    from ekran.ui.notify import DoneToast

    f = tmp_path / "a.mp4"
    f.write_bytes(b"v")
    t = DoneToast(f, 2.0, can_blur=True)
    got = []
    t.trim_requested.connect(lambda: got.append(1))
    t.show()
    t.trim_btn.click()
    assert got == [1]
