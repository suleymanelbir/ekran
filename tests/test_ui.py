from pathlib import Path

import pytest

from ekran.recorder import CapturePlan, RecorderError, RecordResult
from ekran.ui.hotkey import MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, parse_hotkey

# --- kısayol çözümleme ----------------------------------------------------


def test_parse_default_hotkey():
    assert parse_hotkey("Ctrl+Shift+R") == (MOD_CONTROL | MOD_SHIFT, ord("R"))


def test_parse_function_key_and_spaces():
    assert parse_hotkey(" alt + win + F9 ") == (MOD_ALT | MOD_WIN, 0x78)


@pytest.mark.parametrize("bad", ["", "R", "Ctrl+", "Hyper+R", "Ctrl+Enter", "Ctrl+F25"])
def test_parse_rejects(bad):
    with pytest.raises(ValueError):
        parse_hotkey(bad)


# --- denetleyici ----------------------------------------------------------


class FakeRecorder:
    def __init__(self, fail_start=False, fail_stop=False):
        self.output = Path("kayit.mp4")
        self.plan = CapturePlan("gdigrab", "libx264", 15)
        self.warnings = []
        self.monitor = None
        self.fail_start, self.fail_stop = fail_start, fail_stop
        self._running = False

    @property
    def running(self):
        return self._running

    def start(self):
        if self.fail_start:
            raise RecorderError("başlamadı")
        self._running = True

    def stop(self, timeout=15):
        self._running = False
        if self.fail_stop:
            raise RecorderError("durmadı")
        return RecordResult(self.output, 0, 1.0, 15, 0, 0, self.plan, "")

    wait = stop


def make_ctrl(qapp, rec):
    from ekran.ui.controller import RecordingController

    ctrl = RecordingController(lambda: rec)
    events = {"states": [], "finished": [], "failed": []}
    ctrl.state_changed.connect(events["states"].append)
    ctrl.finished.connect(events["finished"].append)
    ctrl.failed.connect(events["failed"].append)
    return ctrl, events


def test_toggle_starts_then_stops(qapp, wait_until):
    rec = FakeRecorder()
    ctrl, ev = make_ctrl(qapp, rec)
    ctrl.toggle()
    assert wait_until(lambda: ctrl.state == "recording")
    assert ctrl.recorder is rec
    ctrl.toggle()
    assert wait_until(lambda: ev["finished"])
    assert ctrl.state == "idle"
    assert ev["states"] == ["starting", "recording", "stopping", "idle"]
    assert ev["finished"][0].path == Path("kayit.mp4")


def test_presses_while_starting_are_ignored(qapp, wait_until):
    ctrl, ev = make_ctrl(qapp, FakeRecorder())
    ctrl.toggle()
    ctrl.toggle()  # hâlâ "starting": yok sayılmalı
    assert wait_until(lambda: ctrl.state == "recording")
    assert ev["states"].count("starting") == 1


def test_start_failure_returns_to_idle(qapp, wait_until):
    ctrl, ev = make_ctrl(qapp, FakeRecorder(fail_start=True))
    ctrl.toggle()
    assert wait_until(lambda: ev["failed"])
    assert ctrl.state == "idle"
    assert "başlamadı" in ev["failed"][0]


def test_ffmpeg_exiting_on_its_own_is_detected(qapp, wait_until):
    rec = FakeRecorder()
    ctrl, ev = make_ctrl(qapp, rec)
    ctrl.start()
    assert wait_until(lambda: ctrl.state == "recording")
    rec._running = False  # FFmpeg kendiliğinden kapandı
    assert wait_until(lambda: ev["finished"], timeout=3)
    assert ctrl.state == "idle"


# --- görsel parçalar -------------------------------------------------------


def test_format_elapsed():
    from ekran.ui.overlay import format_elapsed

    assert format_elapsed(0) == "00:00"
    assert format_elapsed(75.9) == "01:15"
    assert format_elapsed(3725) == "1:02:05"


def test_human_size():
    from ekran.ui.notify import human_size

    assert human_size(512) == "512 B"
    assert human_size(1_258_291) == "1,2 MB"


def test_file_mime_points_to_file(qapp, tmp_path):
    from ekran.ui.notify import file_mime

    f = tmp_path / "a.mp4"
    f.write_bytes(b"x")
    urls = file_mime(f).urls()
    assert [Path(u.toLocalFile()) for u in urls] == [f]


def test_widgets_build(qapp, tmp_path):
    from ekran.ui import theme
    from ekran.ui.notify import DoneToast
    from ekran.ui.overlay import RecordingBar

    assert not theme.tray_icon(True).isNull()
    assert not theme.tray_icon(False).isNull()
    bar = RecordingBar("Ctrl+Shift+R")
    bar.set_starting()
    assert not bar.stop_btn.isEnabled()
    bar.set_recording(65)
    assert bar.timer.text() == "01:05" and bar.stop_btn.isEnabled()
    f = tmp_path / "ekran_test.mp4"
    f.write_bytes(b"0" * 2048)
    toast = DoneToast(f, 10)
    toast.close()
