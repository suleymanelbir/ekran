"""Ses: aygıt ayrıştırma, komut kurma, seçim ve ayarların saklanması."""

from __future__ import annotations

from pathlib import Path

import pytest

from ekran.config import Settings
from ekran.recorder import Recorder, RecordOptions, audio, build_command, probe
from ekran.recorder.engine import CapturePlan

FF = Path("ffmpeg.exe")
LB = audio.LoopbackDevice("Hoparlör [Loopback]", 8, 48000, 2)

DSHOW_OUT = """
[in#0 @ 000001] "USB Kamera" (video)
[in#0 @ 000001]   Alternative name "@device_pnp_..."
[in#0 @ 000001] "Mikrofon (Realtek(R) Audio)" (audio)
[in#0 @ 000001]   Alternative name "@device_cm_..."
[in#0 @ 000001] "Kulaklık Mikrofonu (USB)" (audio)
dummy: Immediate exit requested
"""


def test_parse_dshow_devices():
    assert audio.parse_dshow_devices(DSHOW_OUT) == [
        "Mikrofon (Realtek(R) Audio)",
        "Kulaklık Mikrofonu (USB)",
    ]
    assert audio.parse_dshow_devices("") == []


def test_pick_mic_prefers_windows_default(monkeypatch):
    audio.dshow_audio_devices.cache_clear()
    monkeypatch.setattr(audio, "dshow_audio_devices",
                        lambda ff: ("Mikrofon (Realtek(R) Audio)", "Kulaklık Mikrofonu (USB)"))
    monkeypatch.setattr(audio, "_default_mic_name", lambda: "Kulaklık Mikrofonu (USB)")
    assert audio.pick_mic("ff") == "Kulaklık Mikrofonu (USB)"
    monkeypatch.setattr(audio, "_default_mic_name", lambda: None)
    assert audio.pick_mic("ff") == "Mikrofon (Realtek(R) Audio)"
    monkeypatch.setattr(audio, "dshow_audio_devices", lambda ff: ())
    assert audio.pick_mic("ff") is None


def _plan(**kw) -> CapturePlan:
    base = {"backend": "gdigrab", "encoder": "libx264", "fps": 15}
    base.update(kw)
    return CapturePlan(**base)


def test_no_audio_command_unchanged():
    cmd = build_command(RecordOptions(audio="none"), _plan(), FF, Path("o.mp4"))
    assert "-c:a" not in cmd and "-filter_complex" not in cmd


def test_system_audio_command():
    plan = _plan(system_audio=True, pipe_path=r"\\.\pipe\x")
    cmd = build_command(RecordOptions(), plan, FF, Path("o.mp4"), base=1000.0)
    s = " ".join(cmd)
    i = cmd.index(r"\\.\pipe\x")
    assert cmd[i - 1] == "-i" and "s16le" in cmd[:i]
    assert "-use_wallclock_as_timestamps" in cmd
    assert "-copyts" in cmd
    assert "[1:a]asetpts=PTS-1000.000000/TB" in s
    assert "first_pts=0" in s and "amix" not in s
    assert cmd[cmd.index("-c:a") + 1] == "aac"
    assert "-t" not in cmd  # süre zamanlayıcıyla


def test_both_audio_command_mixes():
    plan = _plan(system_audio=True, pipe_path=r"\\.\pipe\x", mic="Mikrofon (Realtek(R) Audio)")
    cmd = build_command(RecordOptions(), plan, FF, Path("o.mp4"), base=1000.0)
    assert "audio=Mikrofon (Realtek(R) Audio)" in cmd
    assert "dshow" in cmd
    graph = cmd[cmd.index("-filter_complex") + 1]
    assert "[1:a]" in graph and "[2:a]" in graph and "amix=inputs=2" in graph


def test_ddagrab_audio_uses_rtctime():
    plan = _plan(backend="ddagrab", fps=30, adapter=1, system_audio=True, pipe_path="p")
    cmd = build_command(RecordOptions(), plan, FF, Path("o.mp4"), base=1000.0)
    graph = cmd[cmd.index("-filter_complex") + 1]
    assert graph.startswith("ddagrab=output_idx=0")
    assert "setpts=(RTCTIME-1000000000)/(1000000*TB)[v]" in graph
    assert "[0:a]" in graph  # ddagrab girişi yok; ses ilk -i


@pytest.fixture
def machine(monkeypatch):
    mon = probe.Monitor(0, 0, 0, "GPU", r"\\.\DISPLAY1", 0, 0, 1920, 1080, True)
    monkeypatch.setattr(probe, "list_monitors", lambda: [mon])
    monkeypatch.setattr(probe, "ddagrab_error", lambda *a: "yok")
    monkeypatch.setattr(probe, "encoder_works", lambda ff, enc: enc == "libx264")
    monkeypatch.setattr(audio, "loopback_device", lambda: LB)
    monkeypatch.setattr(audio, "pick_mic", lambda ff: None)


def test_recorder_default_is_system_audio(machine):
    rec = Recorder(RecordOptions(output=Path("o.mp4")), ffmpeg=FF)
    assert rec.plan.system_audio and rec.plan.mic is None
    assert rec.plan.pipe_path.startswith("\\\\.\\pipe\\ekran_ses_")


def test_recorder_missing_mic_warns(machine):
    rec = Recorder(RecordOptions(output=Path("o.mp4"), audio="both"), ffmpeg=FF)
    assert rec.plan.system_audio and rec.plan.mic is None
    assert any("Mikrofon bulunamadı" in w for w in rec.warnings)


def test_recorder_mic(machine, monkeypatch):
    monkeypatch.setattr(audio, "pick_mic", lambda ff: "Mik")
    rec = Recorder(RecordOptions(output=Path("o.mp4"), audio="mic"), ffmpeg=FF)
    assert not rec.plan.system_audio and rec.plan.mic == "Mik"


def test_recorder_bad_audio(machine):
    from ekran.recorder import RecorderError

    with pytest.raises(RecorderError):
        Recorder(RecordOptions(output=Path("o.mp4"), audio="yuksek"), ffmpeg=FF)


def test_settings_roundtrip(tmp_path):
    assert Settings.load(tmp_path).audio == "system"
    s = Settings()
    s.audio = "both"
    s.save(tmp_path)
    assert Settings.load(tmp_path).audio == "both"
    (tmp_path / "ayarlar.json").write_text('{"audio": "çok"}', encoding="utf-8")
    assert Settings.load(tmp_path).audio == "system"
    (tmp_path / "ayarlar.json").write_text("bozuk", encoding="utf-8")
    assert Settings.load(tmp_path).audio == "system"


def test_bar_mic_indicator(qapp):
    from ekran.ui.overlay import RecordingBar

    bar = RecordingBar("Ctrl+Shift+R")
    bar.set_audio(system=True, mic=False)
    assert not bar.mic_chip.isVisibleTo(bar) and bar.speaker.isVisibleTo(bar)
    bar.set_audio(system=False, mic=True)
    assert bar.mic_chip.isVisibleTo(bar) and not bar.speaker.isVisibleTo(bar)
    bar.close()
