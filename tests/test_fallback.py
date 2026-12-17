"""Başlayamayan kayıt: boş dosya temizliği, uyumlu ayarlarla yeniden deneme, tepsi tıklaması."""

import subprocess
import sys
import threading
from pathlib import Path
from typing import ClassVar

import pytest

from ekran.config import Settings
from ekran.recorder import CapturePlan, Recorder, RecorderError, RecordOptions, RecordResult
from ekran.recorder.engine import fallback_options


def test_fallback_options_levels():
    o = RecordOptions(audio="both")
    assert fallback_options(o, 0) is o
    one = fallback_options(o, 1)
    assert (one.encoder, one.backend, one.audio) == ("libx264", "gdigrab", "both")
    two = fallback_options(o, 2)
    assert (two.encoder, two.backend, two.audio) == ("libx264", "gdigrab", "none")


def _finished_recorder(out: Path, code: int) -> Recorder:
    """FFmpeg'i bitmiş gibi duran, yoklama yapmayan Recorder."""
    rec = object.__new__(Recorder)
    rec.output = out
    rec.plan = CapturePlan("gdigrab", "libx264", 15)
    rec._proc = subprocess.Popen([sys.executable, "-c", f"import sys; sys.exit({code})"],
                                 stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    rec._stderr_chunks = []
    rec._stop_at = None
    rec._timer_cancel = threading.Event()
    rec._stderr_thread = threading.Thread(target=rec._drain_stderr)
    rec._stderr_thread.start()
    rec._timer = rec._loopback = rec._cut_at = None
    rec._t0 = 0.0
    return rec


@pytest.mark.parametrize("code", [1, 0])
def test_empty_output_is_removed_and_reported(tmp_path, code):
    out = tmp_path / "kayit.mp4"
    out.touch()  # FFmpeg dosyayı açtı ama hiçbir şey yazamadı
    with pytest.raises(RecorderError):
        _finished_recorder(out, code).wait(5)
    assert not out.exists()


def _box(kind: bytes, payload: bytes = b"") -> bytes:
    return (8 + len(payload)).to_bytes(4, "big") + kind + payload


def test_failed_recording_keeps_complete_file(tmp_path):
    out = tmp_path / "kayit.mp4"
    out.write_bytes(_box(b"ftyp", b"isom") + _box(b"moov", b"x" * 40) + _box(b"mdat", b"y" * 100))
    with pytest.raises(RecorderError):
        _finished_recorder(out, 1).wait(5)
    assert out.exists()  # moov var: oynatılabilir, kullanıcı kurtarabilsin


@pytest.mark.parametrize("data", [
    _box(b"ftyp", b"isom") + _box(b"mdat", b"y" * 5000),  # moov hiç yazılmadı
    b"yarim",  # çöp
    _box(b"ftyp", b"isom") + (10**9).to_bytes(4, "big") + b"mdat",  # kesik büyük kutu
])
def test_failed_recording_removes_unplayable_file(tmp_path, data):
    out = tmp_path / "kayit.mp4"
    out.write_bytes(data)
    with pytest.raises(RecorderError):
        _finished_recorder(out, 1).wait(5)
    assert not out.exists()


def test_mp4_complete_handles_64bit_box(tmp_path):
    from ekran.recorder.engine import mp4_complete

    big = (1).to_bytes(4, "big") + b"mdat" + (16 + 30).to_bytes(8, "big") + b"z" * 30
    ok = tmp_path / "a.mp4"
    ok.write_bytes(_box(b"ftyp", b"isom") + big + _box(b"moov"))
    assert mp4_complete(ok)
    assert not mp4_complete(tmp_path / "yok.mp4")


class DyingRecorder:
    """opts'a göre davranan sahte kaydedici: ddagrab/donanım ya da sesle başlayınca hemen ölür."""

    dies_with_audio = False
    always_dead = False
    made: ClassVar[list] = []

    def __init__(self, opts, ffmpeg=None):
        self.opts, self.ffmpeg = opts, ffmpeg
        self.output = opts.output or Path("kayit.mp4")
        compat = opts.backend == "gdigrab"
        self.plan = CapturePlan("gdigrab" if compat else "ddagrab", "libx264" if compat else "h264_qsv",
                                15, system_audio=opts.audio != "none")
        self.warnings, self.monitor = [], None
        self._running = False
        self.dead = self.always_dead or not compat or (self.dies_with_audio and opts.audio != "none")
        DyingRecorder.made.append(self)

    @property
    def running(self):
        return self._running

    def start(self):
        self._running = not self.dead

    def stop(self, timeout=15):
        self._running = False
        if self.dead:
            raise RecorderError("FFmpeg hata verdi (kod 1)")
        return RecordResult(self.output, 0, 1.0, 15, 0, 0, self.plan, "")

    def set_mic_muted(self, muted):
        return False


@pytest.fixture
def dying(monkeypatch):
    from ekran.ui import controller

    DyingRecorder.made = []
    monkeypatch.setattr(DyingRecorder, "dies_with_audio", False)
    monkeypatch.setattr(DyingRecorder, "always_dead", False)
    monkeypatch.setattr(controller, "Recorder", DyingRecorder)
    return controller


def _ctrl(controller):
    ctrl = controller.RecordingController(lambda: DyingRecorder(RecordOptions(audio="system")))
    ev = {"states": [], "finished": [], "failed": []}
    ctrl.state_changed.connect(ev["states"].append)
    ctrl.finished.connect(ev["finished"].append)
    ctrl.failed.connect(ev["failed"].append)
    return ctrl, ev


def test_early_exit_retries_with_compatible_settings(qapp, wait_until, dying):
    ctrl, ev = _ctrl(dying)
    ctrl.start()
    assert wait_until(lambda: ctrl.fallback == 1 and ctrl.state == "recording", timeout=5)
    rec = ctrl.recorder
    assert (rec.opts.backend, rec.opts.encoder, rec.opts.audio) == ("gdigrab", "libx264", "system")
    assert rec.warnings and not ev["failed"]
    assert ev["states"] == ["starting", "recording", "starting", "recording"]
    ctrl.stop()
    assert wait_until(lambda: ev["finished"])


def test_early_exit_drops_audio_as_last_resort(qapp, wait_until, dying):
    DyingRecorder.dies_with_audio = True
    ctrl, ev = _ctrl(dying)
    ctrl.start()
    assert wait_until(lambda: ctrl.fallback == 2 and ctrl.state == "recording", timeout=5)
    assert ctrl.recorder.opts.audio == "none" and not ev["failed"]
    ctrl.stop()
    assert wait_until(lambda: ev["finished"])


def test_exhausted_fallback_reports_failure(qapp, wait_until, dying):
    DyingRecorder.always_dead = True  # her ayarda ölür
    ctrl, ev = _ctrl(dying)
    ctrl.start()
    assert wait_until(lambda: ev["failed"], timeout=6)
    assert ctrl.state == "idle" and ctrl.fallback == 2
    assert len(DyingRecorder.made) == 3  # olağan, uyumlu, sessiz


def test_late_exit_is_not_retried(qapp, wait_until, dying, monkeypatch):
    monkeypatch.setattr(dying, "EARLY_EXIT_S", 0.0)
    ctrl, ev = _ctrl(dying)
    ctrl.start()
    assert wait_until(lambda: ev["failed"], timeout=5)
    assert ctrl.fallback == 0 and len(DyingRecorder.made) == 1


def _tray(tmp_path, monkeypatch, **kw):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from ekran.ui import tray as tray_mod

    t = tray_mod.TrayApp(Settings(output_dir=tmp_path / "o", **kw))
    calls = {"menu": 0, "toggle": 0}
    monkeypatch.setattr(t.menu, "popup", lambda *_: calls.__setitem__("menu", calls["menu"] + 1))
    monkeypatch.setattr(t, "toggle_recording", lambda: calls.__setitem__("toggle", calls["toggle"] + 1))
    return t, calls, tray_mod.QSystemTrayIcon


def _close(t):
    t.bar.close()
    t.frame.close()


def test_tray_click_opens_menu_by_default(qapp, tmp_path, monkeypatch):
    t, calls, icon = _tray(tmp_path, monkeypatch)
    t._on_tray_activated(icon.Trigger)
    t._on_tray_activated(icon.Context)  # sağ tık: Qt menüyü kendi açar
    assert calls == {"menu": 1, "toggle": 0}
    assert "tıkla" not in t.tray.toolTip()
    _close(t)


def test_tray_click_records_when_enabled(qapp, tmp_path, monkeypatch):
    t, calls, icon = _tray(tmp_path, monkeypatch, click_records=True)
    t._on_tray_activated(icon.Trigger)
    assert calls == {"menu": 0, "toggle": 1}
    assert "tıkla" in t.tray.toolTip()
    _close(t)


def test_click_records_is_saved(tmp_path):
    Settings(click_records=True).save(tmp_path)
    assert Settings.load(tmp_path).click_records is True
    assert Settings().click_records is False


def test_fallback_applies_to_next_recordings_and_failure_box(qapp, tmp_path, monkeypatch):
    t, _calls, _icon = _tray(tmp_path, monkeypatch)
    t.ctrl.fallback = 2
    o = t.options()
    assert (o.backend, o.encoder, o.audio) == ("gdigrab", "libx264", "none")
    t._on_failed("FFmpeg hata verdi (kod 1):\nson satır")
    assert t._fail_box.isVisible() and "son satır" in t._fail_box.detailedText()
    t._fail_box.close()
    _close(t)
