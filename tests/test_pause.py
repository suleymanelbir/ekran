"""Duraklat / sürdür: parçalar ayrı dosyalara yazılır, durdurunca tek dosyada birleşir."""

from __future__ import annotations

import dataclasses
import subprocess
from pathlib import Path

import pytest

from ekran import convert
from ekran.ffmpeg import FFmpegNotFound, find_ffmpeg
from ekran.recorder import CapturePlan, RecorderError, RecordOptions, RecordResult
from ekran.ui.controller import IDLE, PAUSED, RECORDING, RecordingController, part_path

try:
    FFMPEG = find_ffmpeg()
except FFmpegNotFound:
    FFMPEG = None
needs_ffmpeg = pytest.mark.skipif(FFMPEG is None, reason="FFmpeg yok")


def _make_clip(path: Path, seconds: float, color: str) -> None:
    subprocess.run(
        [str(FFMPEG), "-hide_banner", "-loglevel", "error", "-y",
         "-f", "lavfi", "-i", f"color=c={color}:s=160x90:r=15:d={seconds}",
         "-f", "lavfi", "-i", f"sine=f=440:d={seconds}",
         "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-shortest", "-video_track_timescale", "90000", str(path)],
        check=True,
    )


class ClipRecorder:
    """Sahte kaydedici: start/stop arasında gerçek küçük bir video dosyası yazar."""

    made: list[ClipRecorder] = []  # noqa: RUF012
    seconds = 1.0               # yazılan parçanın uzunluğu
    cut_at: float | None = None  # durdurma isteğinin parçadaki yeri (sesli kayıt)

    def __init__(self, output: Path, color: str = "red", fail_start: bool = False):
        self.output = output
        self.opts = RecordOptions(output=output)
        self.plan = CapturePlan("gdigrab", "libx264", 15, mic="Mik")
        self.warnings: list[str] = []
        self.monitor = None
        self.color, self.fail_start = color, fail_start
        self.mic_muted = False
        self.running = False
        ClipRecorder.made.append(self)

    def start(self):
        if self.fail_start:
            raise RecorderError("başlamadı")
        self.running = True

    def set_mic_muted(self, muted):
        self.mic_muted = muted
        return True

    def stop(self, timeout=15):
        self.running = False
        _make_clip(self.output, self.seconds, self.color)
        return RecordResult(self.output, 0, 1.0, 15, 0, 0, self.plan, "", cut_at=self.cut_at)


@pytest.fixture
def ctrl_for(qapp, tmp_path):
    ClipRecorder.made = []
    ClipRecorder.seconds, ClipRecorder.cut_at = 1.0, None
    colors = iter(["red", "green", "blue", "white"])

    def build(fail_on: int | None = None):
        def make():
            n = len(ClipRecorder.made) + 1
            return ClipRecorder(tmp_path / "kayit.mp4", next(colors), fail_start=n == fail_on)

        ctrl = RecordingController(make)
        ev = {"finished": [], "failed": [], "states": []}
        ctrl.finished.connect(ev["finished"].append)
        ctrl.failed.connect(ev["failed"].append)
        ctrl.state_changed.connect(ev["states"].append)
        return ctrl, ev

    return build


def test_part_path_is_unique(tmp_path):
    final = tmp_path / "a.mp4"
    assert part_path(final, 1).name == "a.parca1.mp4"
    (tmp_path / "a.parca1.mp4").write_bytes(b"x")
    assert part_path(final, 1).name == "a.parca1_2.mp4"


def test_concat_list_escapes_quotes(tmp_path):
    text = convert.concat_list([tmp_path / "it's.mp4"])
    assert text.startswith("file '") and "it'\\''s.mp4" in text


@needs_ffmpeg
def test_pause_resume_stop_joins_parts(ctrl_for, tmp_path, wait_until):
    ctrl, ev = ctrl_for()
    ctrl.start()
    assert wait_until(lambda: ctrl.state == RECORDING, timeout=20)
    ctrl.pause()
    assert wait_until(lambda: ctrl.state == PAUSED, timeout=20)
    assert (tmp_path / "kayit.parca1.mp4").exists() and not (tmp_path / "kayit.mp4").exists()
    frozen = ctrl.elapsed
    assert ctrl.elapsed == frozen  # duraklatmada sayaç durur
    ctrl.resume()
    assert wait_until(lambda: ctrl.state == RECORDING, timeout=20)
    assert ClipRecorder.made[-1].output.name == "kayit.parca2.mp4"
    ctrl.stop()
    assert wait_until(lambda: ev["finished"], timeout=30), ev["failed"]
    r = ev["finished"][0]
    assert r.path == tmp_path / "kayit.mp4" and r.frames == 30 and r.elapsed == pytest.approx(2.0)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["kayit.mp4"]  # parçalar silindi
    info = convert.probe(r.path)
    assert info.duration == pytest.approx(2.0, abs=0.15)
    assert ev["states"] == ["starting", "recording", "pausing", "paused", "resuming",
                            "recording", "stopping", "idle"]


def test_concat_list_outpoints(tmp_path):
    text = convert.concat_list([tmp_path / "a.mp4", tmp_path / "b.mp4"], [2.5, None])
    lines = text.splitlines()
    assert lines[0].startswith("file '") and lines[1] == "outpoint 2.500"
    assert lines[2].startswith("file '") and len(lines) == 3


@needs_ffmpeg
def test_parts_cut_at_pause_moment(ctrl_for, tmp_path, wait_until):
    """FFmpeg 'q'yu geç işlese de parça duraklat'a basılan anda biter: süre kaymaz."""
    ClipRecorder.seconds, ClipRecorder.cut_at = 1.5, 1.0
    ctrl, ev = ctrl_for()
    ctrl.start()
    assert wait_until(lambda: ctrl.state == RECORDING, timeout=20)
    ctrl.pause()
    assert wait_until(lambda: ctrl.state == PAUSED, timeout=20)
    ctrl.resume()
    assert wait_until(lambda: ctrl.state == RECORDING, timeout=20)
    ctrl.stop()
    assert wait_until(lambda: ev["finished"], timeout=30), ev["failed"]
    info = convert.probe(ev["finished"][0].path)
    assert info.duration == pytest.approx(2.0, abs=0.15)  # kesilmeseydi 3,0 sn


@needs_ffmpeg
def test_stop_while_paused(ctrl_for, tmp_path, wait_until):
    ctrl, ev = ctrl_for()
    ctrl.start()
    assert wait_until(lambda: ctrl.state == RECORDING, timeout=20)
    ctrl.pause()
    assert wait_until(lambda: ctrl.state == PAUSED, timeout=20)
    ctrl.toggle()  # duraklatılmışken başlat/durdur kısayolu durdurur
    assert wait_until(lambda: ev["finished"], timeout=30)
    assert ev["finished"][0].path == tmp_path / "kayit.mp4"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["kayit.mp4"]
    assert ctrl.state == IDLE


def test_no_pause_keeps_single_file(ctrl_for, tmp_path, wait_until):
    if FFMPEG is None:
        pytest.skip("FFmpeg yok")
    ctrl, ev = ctrl_for()
    ctrl.start()
    assert wait_until(lambda: ctrl.state == RECORDING, timeout=20)
    ctrl.stop()
    assert wait_until(lambda: ev["finished"], timeout=30)
    assert ev["finished"][0].path == tmp_path / "kayit.mp4"


@needs_ffmpeg
def test_resume_failure_keeps_recorded_part(ctrl_for, tmp_path, wait_until):
    ctrl, ev = ctrl_for(fail_on=2)
    ctrl.start()
    assert wait_until(lambda: ctrl.state == RECORDING, timeout=20)
    ctrl.pause()
    assert wait_until(lambda: ctrl.state == PAUSED, timeout=20)
    ctrl.resume()
    assert wait_until(lambda: ev["finished"], timeout=30)
    assert "sürdürülemedi" in ev["failed"][0]
    r = ev["finished"][0]
    assert r.path.exists() and ctrl.state == IDLE


def test_mic_mute_carries_to_next_part(ctrl_for, wait_until):
    if FFMPEG is None:
        pytest.skip("FFmpeg yok")
    ctrl, _ev = ctrl_for()
    ctrl.start()
    assert wait_until(lambda: ctrl.state == RECORDING, timeout=20)
    assert ctrl.set_mic_muted(True) and ctrl.mic_muted
    ctrl.pause()
    assert wait_until(lambda: ctrl.state == PAUSED, timeout=20)
    assert not ctrl.set_mic_muted(False)  # duraklatmada değişmez
    ctrl.resume()
    assert wait_until(lambda: ctrl.state == RECORDING, timeout=20)
    rec = ClipRecorder.made[-1]
    assert rec.mic_muted and rec.opts.mic_muted
    ctrl.stop()
    assert wait_until(lambda: ctrl.state == IDLE, timeout=30)


def test_mic_starts_muted_in_command():
    from ekran.recorder.engine import build_command

    plan = dataclasses.replace(CapturePlan("gdigrab", "libx264", 15), mic="Mik")
    cmd = build_command(RecordOptions(mic_muted=True), plan, Path("ff.exe"), Path("o.mp4"), base=1.0)
    graph = cmd[cmd.index("-filter_complex") + 1]
    assert "volume@mic=0," in graph
    assert cmd[cmd.index("-video_track_timescale") + 1] == "90000"


def test_bar_pause_states(qapp):
    from ekran.ui.overlay import RecordingBar

    bar = RecordingBar("Ctrl+Shift+R")
    got = []
    bar.pause_clicked.connect(lambda: got.append(1))
    bar.set_recording(5)
    assert bar.pause_btn.isEnabled() and not bar.pause_btn.isChecked()
    bar.pause_btn.click()
    assert got == [1]
    bar.set_paused(65)
    assert bar.status.text() == "Duraklatıldı" and bar.timer.text() == "01:05"
    assert bar.pause_btn.isChecked() and bar.stop_btn.isEnabled()
    bar.set_transition("Sürdürülüyor…", False)
    assert not bar.pause_btn.isEnabled() and not bar.stop_btn.isEnabled()
    bar.set_recording(66)
    assert bar.pause_btn.isEnabled() and not bar.pause_btn.isChecked()
    bar.close()
