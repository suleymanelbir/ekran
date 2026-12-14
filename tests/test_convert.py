"""Kayıt sonrası dönüştürmeler: gerçek FFmpeg ile küçük test videoları üzerinde."""

from __future__ import annotations

import subprocess

import pytest

from ekran import convert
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
