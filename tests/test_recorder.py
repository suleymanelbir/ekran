from pathlib import Path

import pytest

from ekran.recorder import Recorder, RecorderError, RecordOptions, Region, build_command, probe
from ekran.recorder.engine import _parse_stats

FF = Path("ffmpeg.exe")
OUT = Path("out.mp4")


def arg(cmd, flag):
    return cmd[cmd.index(flag) + 1]


# --- komut kurma ---------------------------------------------------------


def test_gdigrab_fullscreen_command():
    cmd = build_command(
        RecordOptions(duration=5, fps=30), FF, OUT, "gdigrab", "libx264", Region(0, 0, 1920, 1080)
    )
    assert arg(cmd, "-f") == "gdigrab"
    assert arg(cmd, "-i") == "desktop"
    assert arg(cmd, "-video_size") == "1920x1080"
    assert arg(cmd, "-t") == "5"
    assert arg(cmd, "-c:v") == "libx264"
    assert arg(cmd, "-preset") == "ultrafast"
    assert arg(cmd, "-pix_fmt") == "yuv420p"
    assert cmd[-1] == str(OUT)
    assert "-nostdin" not in cmd  # stop() stdin'e 'q' yazar


def test_ddagrab_command_downloads_frames():
    cmd = build_command(RecordOptions(fps=30), FF, OUT, "ddagrab", "h264_nvenc")
    assert arg(cmd, "-f") == "lavfi"
    assert arg(cmd, "-i").startswith("ddagrab=output_idx=0:framerate=30")
    assert arg(cmd, "-vf").startswith("hwdownload,format=bgra")
    assert arg(cmd, "-c:v") == "h264_nvenc"
    assert arg(cmd, "-pix_fmt") == "nv12"


def test_ddagrab_region():
    cmd = build_command(RecordOptions(), FF, OUT, "ddagrab", "libx264", Region(10, 20, 640, 480))
    assert ":offset_x=10:offset_y=20:video_size=640x480" in arg(cmd, "-i")


def test_window_command():
    cmd = build_command(RecordOptions(window="Not Defteri"), FF, OUT)
    assert arg(cmd, "-i") == "title=Not Defteri"


@pytest.mark.parametrize("enc", ["h264_nvenc", "h264_qsv", "h264_amf", "libx264"])
def test_each_encoder_has_args(enc):
    cmd = build_command(RecordOptions(), FF, OUT, "gdigrab", enc)
    assert arg(cmd, "-c:v") == enc


# --- seçim ve geri dönüş -------------------------------------------------


@pytest.fixture
def machine(monkeypatch):
    """Sahte makine: monitör, ddagrab durumu ve çalışan kodlayıcılar ayarlanabilir."""
    state = {"size": (1920, 1080), "dda": None, "encoders": {"libx264"}}
    monkeypatch.setattr(probe, "primary_monitor_size", lambda: state["size"])
    monkeypatch.setattr(probe, "ddagrab_error", lambda ff, idx=0: state["dda"])
    monkeypatch.setattr(probe, "encoder_works", lambda ff, name: name in state["encoders"])
    return state


def make(**kw):
    return Recorder(RecordOptions(output=OUT, **kw), ffmpeg=FF)


def test_auto_prefers_ddagrab_and_gpu_encoder(machine):
    machine["encoders"] = {"h264_qsv", "h264_amf", "libx264"}
    rec = make()
    assert (rec.backend, rec.encoder) == ("ddagrab", "h264_qsv")
    assert rec.warnings == []


def test_falls_back_to_gdigrab_with_warning(machine):
    machine["dda"] = "Generic error in an external library"
    rec = make()
    assert rec.backend == "gdigrab"
    assert rec.region == Region(0, 0, 1920, 1080)  # tam ekran = birincil monitör
    assert any("gdigrab" in w for w in rec.warnings)
    assert any("libx264" in w for w in rec.warnings)


def test_forced_ddagrab_raises_when_unavailable(machine):
    machine["dda"] = "hata"
    with pytest.raises(RecorderError):
        make(backend="ddagrab")


def test_region_outside_primary_uses_gdigrab(machine):
    rec = make(region=Region(1900, 0, 400, 300))
    assert rec.backend == "gdigrab"
    assert rec.warnings


def test_window_always_gdigrab(machine):
    assert make(window="Hesap Makinesi").backend == "gdigrab"


def test_explicit_encoder_skips_probe(machine):
    assert make(encoder="h264_nvenc").encoder == "h264_nvenc"


# --- diğer ---------------------------------------------------------------


@pytest.mark.parametrize("bad", ["1,2,3", "0,0,0,10", "a,b,c,d"])
def test_region_parse_rejects(bad):
    with pytest.raises(ValueError):
        Region.parse(bad)


def test_parse_stats_takes_last_line():
    log = "frame=   10 fps=30 dup=1 drop=0 speed=1x\rframe=  150 fps=30 dup=2 drop=3 speed=1x\n"
    assert _parse_stats(log) == (150, 3, 2)
