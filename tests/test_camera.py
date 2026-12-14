"""Köşede kamera görüntüsü: aygıt listesi, FFmpeg besleyici, balon ve tepsi bağlantısı.

Bu makinede kamera olmayabilir: besleyici FFmpeg'in sentetik kaynağıyla (lavfi) denenir.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QRect

from ekran import camera
from ekran.ffmpeg import FFmpegNotFound, find_ffmpeg

try:
    FFMPEG = str(find_ffmpeg())
except FFmpegNotFound:
    FFMPEG = None

needs_ffmpeg = pytest.mark.skipif(FFMPEG is None, reason="FFmpeg yok")

LISTING = '''[dshow @ 0000] "Integrated Camera" (video)
[dshow @ 0000]   Alternative name "@device_pnp_\\\\?\\usb#vid_04f2"
[dshow @ 0000] "OBS Virtual Camera" (none)
[dshow @ 0000] "Mikrofon (Realtek(R) Audio)" (audio)
[dshow @ 0000] "Logi C920" (video)
'''


def fake_feed(size="640x480"):
    return camera.feed_command(FFMPEG, ["-f", "lavfi", "-i", f"testsrc2=size={size}:rate=24"])


def test_parse_and_resolve():
    devices = camera.parse_video_devices(LISTING)
    assert devices == ["Integrated Camera", "Logi C920"]
    assert camera.resolve_device("", devices) is None
    assert camera.resolve_device("auto", devices) == "Integrated Camera"
    assert camera.resolve_device("Logi C920", devices) == "Logi C920"
    assert camera.resolve_device("Logi C920", ["Integrated Camera"]) is None  # takılı değil
    assert camera.resolve_device("auto", ()) is None


def test_feed_command_shape():
    cmd = camera.feed_command("ffmpeg", camera.dshow_input("Logi C920"))
    assert cmd[cmd.index("-i") + 1] == "video=Logi C920"
    vf = cmd[cmd.index("-vf") + 1]
    assert "crop='min(iw,ih)'" in vf and f"scale={camera.FRAME}:{camera.FRAME}" in vf
    assert cmd[-3:] == ["-f", "rawvideo", "-"] and "rgb24" in cmd


@needs_ffmpeg
def test_feed_reads_square_frames(qapp, wait_until):
    from ekran.ui.camera import CameraFeed

    feed = CameraFeed(fake_feed())
    frames = []
    feed.frame.connect(frames.append)
    feed.start()
    try:
        assert wait_until(lambda: len(frames) >= 3, timeout=15)
        img = frames[-1]
        assert (img.width(), img.height()) == (camera.FRAME, camera.FRAME) and not img.isNull()
    finally:
        feed.stop()
    assert not feed.running


@needs_ffmpeg
def test_feed_reports_failure(qapp, wait_until):
    from ekran.ui.camera import CameraFeed

    feed = CameraFeed(camera.feed_command(FFMPEG, ["-f", "lavfi", "-i", "yokboylebirkaynak"]))
    errors = []
    feed.failed.connect(errors.append)
    feed.start()
    assert wait_until(lambda: errors, timeout=15)
    feed.stop()


def test_bubble_place_resize_and_corners(qapp):
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QWheelEvent

    from ekran.ui.camera import CameraBubble

    b = CameraBubble(200)
    area = QRect(100, 50, 1280, 720)
    b.place(area)
    assert b.size().width() == 200
    assert b.pos() == QPoint(100 + 1280 - 1 - 200 - 24, 50 + 720 - 1 - 200 - 24)  # sağ alt
    b.mouseDoubleClickEvent(None)
    assert b.corner == "bl" and b.x() == 100 + 24
    b.show()
    wheel = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(), QPoint(0, 120), Qt.NoButton,
                        Qt.NoModifier, Qt.NoScrollPhase, False)
    b.wheelEvent(wheel)
    assert b.width() == 220
    b.set_diameter(5000)
    assert b.width() == 480  # sınırlı
    b.close()


@needs_ffmpeg
def test_tray_camera_lifecycle(qapp, tmp_path, monkeypatch, wait_until):
    from ekran.config import Settings
    from ekran.ui import tray as tray_mod
    from ekran.ui.controller import IDLE

    monkeypatch.setenv("APPDATA", str(tmp_path))
    app = tray_mod.TrayApp(Settings(output_dir=tmp_path, camera="auto", camera_size="small"))
    try:
        # kamera yoksa: uyarı, kayıt kamerasız
        app._cameras = ()
        msgs = []
        monkeypatch.setattr(app.tray, "showMessage", lambda *a: msgs.append(a))
        app._start_camera(QRect(0, 0, 800, 600))
        assert not app.cam.active and "Kamera bulunamadı" in msgs[0][1]

        # sahte kamera: balon kaydedilen alanın köşesinde, kare gelince görüntülü
        monkeypatch.setattr(app, "_camera_command", fake_feed)
        app._start_camera(QRect(0, 0, 800, 600))
        bubble = app.cam.bubble
        assert app.cam.active and bubble.isVisible() and bubble.width() == camera.SIZES["small"]
        assert QRect(0, 0, 800, 600).contains(bubble.geometry())
        assert wait_until(lambda: bubble.image is not None, timeout=15)
        # kayıt bitince (ya da geri sayım iptalinde) kapanır
        app._on_state(IDLE)
        assert not app.cam.active and app.cam.bubble is None
        app._start_camera(None)
        app._on_countdown_cancelled()
        assert not app.cam.active

        # ayar kapalıysa hiç açılmaz
        monkeypatch.undo()
        monkeypatch.setenv("APPDATA", str(tmp_path))
        app.settings.camera = ""
        assert app._camera_command() is None
    finally:
        app.cam.stop()
        app.bar.close()
        app.frame.close()


def test_settings_camera_choices(qapp):
    from ekran.config import Settings
    from ekran.ui.settings import SettingsDialog

    dlg = SettingsDialog(Settings(camera="Logi C920", camera_size="large"),
                         cameras=("Integrated Camera",))
    items = [dlg.camera.itemData(i) for i in range(dlg.camera.count())]
    assert items == ["", "auto", "Integrated Camera", "Logi C920"]  # takılı olmayan seçim kalır
    assert dlg.camera.currentData() == "Logi C920" and dlg.camera_size.currentData() == "large"
    dlg.camera.setCurrentIndex(0)
    dlg._save()
    assert dlg.result_settings.camera == "" and dlg.result_settings.camera_size == "large"
    none = SettingsDialog(Settings(), cameras=())
    assert "bulunamadı" in none.camera.itemText(1)
    dlg.close()
    none.close()
