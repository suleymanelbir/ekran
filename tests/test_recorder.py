from pathlib import Path

import pytest

from ekran.recorder import (
    CapturePlan,
    Monitor,
    Recorder,
    RecorderError,
    RecordOptions,
    Region,
    build_command,
    engine,
    probe,
)
from ekran.recorder.engine import _parse_stats

FF = Path("ffmpeg.exe")
OUT = Path("out.mp4")

# Geliştirme makinesindeki düzen: birincil monitör eski Radeon'da, ikincisi Intel'de
RADEON = Monitor(0, 0, 0, "ATI Radeon HD 3450", r"\\.\DISPLAY1", 0, 0, 1920, 1080, True)
INTEL = Monitor(1, 1, 0, "Intel HD 4400", r"\\.\DISPLAY3", 1920, 60, 1280, 1024, False)


def arg(cmd, flag):
    return cmd[cmd.index(flag) + 1]


# --- komut kurma ---------------------------------------------------------


def test_gdigrab_command():
    plan = CapturePlan("gdigrab", "libx264", 15, Region(0, 0, 1920, 1080))
    cmd = build_command(RecordOptions(duration=5), plan, FF, OUT)
    assert arg(cmd, "-f") == "gdigrab"
    assert arg(cmd, "-framerate") == "15"
    assert arg(cmd, "-i") == "desktop"
    assert arg(cmd, "-video_size") == "1920x1080"
    assert arg(cmd, "-t") == "5"
    assert arg(cmd, "-c:v") == "libx264"
    assert arg(cmd, "-preset") == "ultrafast"
    assert arg(cmd, "-pix_fmt") == "yuv420p"
    assert cmd[-1] == str(OUT)
    assert "-nostdin" not in cmd  # stop() stdin'e 'q' yazar


def test_ddagrab_command_targets_adapter():
    plan = CapturePlan("ddagrab", "h264_nvenc", 30, adapter=1, output=0)
    cmd = build_command(RecordOptions(), plan, FF, OUT)
    # -f lavfi -i yerine -filter_complex: yoksa -filter_hw_device yok sayılır
    assert "lavfi" not in cmd
    assert arg(cmd, "-init_hw_device") == "d3d11va=ekran_gpu:1"
    assert arg(cmd, "-filter_hw_device") == "ekran_gpu"
    graph = arg(cmd, "-filter_complex")
    assert graph.startswith("ddagrab=output_idx=0:framerate=30:draw_mouse=1,hwdownload,format=bgra")
    assert arg(cmd, "-c:v") == "h264_nvenc"
    assert arg(cmd, "-pix_fmt") == "nv12"


def test_ddagrab_region_is_monitor_relative():
    plan = CapturePlan("ddagrab", "libx264", 30, Region(10, 20, 640, 480), adapter=1)
    graph = arg(build_command(RecordOptions(), plan, FF, OUT), "-filter_complex")
    assert ":offset_x=10:offset_y=20:video_size=640x480" in graph


def test_window_command():
    plan = CapturePlan("gdigrab", "libx264", 15, window="Not Defteri")
    cmd = build_command(RecordOptions(), plan, FF, OUT)
    assert arg(cmd, "-i") == "title=Not Defteri"
    assert "-video_size" not in cmd


@pytest.mark.parametrize("enc", ["h264_nvenc", "h264_qsv", "h264_amf", "libx264"])
def test_each_encoder_has_args(enc):
    cmd = build_command(RecordOptions(), CapturePlan("gdigrab", enc, 15), FF, OUT)
    assert arg(cmd, "-c:v") == enc


# --- seçim ve geri dönüş -------------------------------------------------


@pytest.fixture
def machine(monkeypatch):
    """Sahte makine: monitörler, ddagrab'ın çalıştığı kartlar ve kodlayıcılar ayarlanabilir."""
    state = {
        "monitors": [RADEON, INTEL],
        "dda_ok": {(1, 0)},          # (kart, çıkış) çiftleri
        "encoders": {"libx264"},
    }
    monkeypatch.setattr(probe, "list_monitors", lambda: state["monitors"])
    monkeypatch.setattr(
        probe, "ddagrab_error",
        lambda ff, a=0, o=0: None if (a, o) in state["dda_ok"] else "Failed creating texture",
    )
    monkeypatch.setattr(probe, "encoder_works", lambda ff, name: name in state["encoders"])
    # Ses: bu testler görüntü yolunu sınar; gerçek ses aygıtı yoklanmasın
    from ekran.recorder import audio

    monkeypatch.setattr(
        audio, "loopback_device", lambda: audio.LoopbackDevice("Hoparlör", 1, 48000, 2)
    )
    monkeypatch.setattr(audio, "pick_mic", lambda ff: None)
    return state


def make(**kw):
    return Recorder(RecordOptions(output=OUT, **kw), ffmpeg=FF)


def test_primary_on_old_card_falls_back_to_smooth_gdigrab(machine):
    rec = make()
    p = rec.plan
    assert p.backend == "gdigrab"
    assert p.fps == engine.GDIGRAB_FPS
    assert p.encoder == "libx264"
    assert p.region == Region(0, 0, 1920, 1080)
    assert any("ATI Radeon" in w and "gdigrab" in w for w in rec.warnings)
    assert any("libx264" in w for w in rec.warnings)


def test_second_monitor_routes_ddagrab_to_its_card(machine):
    p = make(monitor=1).plan
    assert (p.backend, p.adapter, p.output, p.fps) == ("ddagrab", 1, 0, engine.DDAGRAB_FPS)
    assert p.region is None  # monitörün tamamı


def test_region_on_second_monitor_becomes_monitor_relative(machine):
    p = make(region=Region(2000, 100, 640, 480)).plan
    assert p.backend == "ddagrab"
    assert p.adapter == 1
    assert p.region == Region(80, 40, 640, 480)


def test_region_across_monitors_uses_gdigrab(machine):
    rec = make(region=Region(1800, 100, 400, 300))
    assert rec.plan.backend == "gdigrab"
    assert rec.plan.region == Region(1800, 100, 400, 300)
    assert any("tek bir monitör" in w for w in rec.warnings)


def test_modern_machine_uses_ddagrab_and_gpu_encoder(machine):
    machine["dda_ok"] = {(0, 0), (1, 0)}
    machine["encoders"] = {"h264_qsv", "h264_amf", "libx264"}
    rec = make()
    assert (rec.plan.backend, rec.plan.encoder, rec.plan.fps) == ("ddagrab", "h264_qsv", 30)
    assert rec.warnings == []


def test_forced_ddagrab_raises_when_unavailable(machine):
    with pytest.raises(RecorderError, match="ATI Radeon"):
        make(backend="ddagrab")


def test_forced_gdigrab_skips_ddagrab(machine):
    machine["dda_ok"] = {(0, 0)}
    assert make(backend="gdigrab").plan.backend == "gdigrab"


def test_explicit_fps_wins_over_fallback_default(machine):
    assert make(fps=20).plan.fps == 20


def test_unknown_monitor_raises(machine):
    with pytest.raises(RecorderError, match="Monitör 5 yok"):
        make(monitor=5)


def test_window_always_gdigrab(machine):
    p = make(window="Hesap Makinesi").plan
    assert (p.backend, p.window) == ("gdigrab", "Hesap Makinesi")


def test_explicit_encoder_skips_probe(machine):
    assert make(encoder="h264_nvenc").plan.encoder == "h264_nvenc"


def test_dxgi_failure_falls_back_to_primary_size(machine, monkeypatch):
    machine["monitors"] = []
    monkeypatch.setattr(probe, "primary_monitor_size", lambda: (1366, 768))
    p = make().plan
    assert p.backend == "gdigrab"
    assert p.region == Region(0, 0, 1366, 768)


# --- diğer ---------------------------------------------------------------


def test_monitor_contains():
    assert INTEL.contains(1920, 60, 1280, 1024)
    assert not INTEL.contains(1919, 60, 10, 10)


@pytest.mark.parametrize("bad", ["1,2,3", "0,0,0,10", "a,b,c,d"])
def test_region_parse_rejects(bad):
    with pytest.raises(ValueError):
        Region.parse(bad)


def test_parse_stats_takes_last_line():
    log = "frame=   10 fps=30 dup=1 drop=0 speed=1x\rframe=  150 fps=30 dup=2 drop=3 speed=1x\n"
    assert _parse_stats(log) == (150, 3, 2)


def test_stop_waits_for_first_audio_before_quit(monkeypatch):
    """Ses akmadan 'q' gönderilirse FFmpeg aac kodlayıcıyı açamaz (EOF); önce veri beklenir."""
    events = []

    class FakeLoop:
        bytes_written = 0

        def wait_first_data(self, timeout):
            events.append(("bekle", timeout))
            return True

    rec = object.__new__(Recorder)
    rec.plan = CapturePlan("ddagrab", "h264_qsv", 30, system_audio=True)
    rec._base = None
    rec._q_sent = False
    rec._loopback = FakeLoop()
    rec._send_quit = lambda: events.append(("q",))
    rec.wait = lambda timeout=None: "bitti"
    monkeypatch.setattr(Recorder, "running", property(lambda self: True))  # süren bir FFmpeg gibi
    assert rec.stop() == "bitti"
    assert events == [("bekle", engine.AUDIO_START_WAIT_S), ("q",)]
