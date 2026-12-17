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


# --- hoparlör değişimi ------------------------------------------------------

import threading
import time
from array import array

from ekran.recorder.audio import DefaultDeviceWatcher, PcmConverter


def _pcm(samples):
    return array("h", samples).tobytes()


def _samples(data):
    a = array("h")
    a.frombytes(data)
    return list(a)


def test_converter_identity_passthrough():
    c = PcmConverter(48000, 2, 48000, 2)
    data = _pcm([1, 2, 3, 4])
    assert c.identity and c.convert(data) is data


def test_converter_channels():
    assert _samples(PcmConverter(48000, 1, 48000, 2).convert(_pcm([5, -7]))) == [5, 5, -7, -7]
    assert _samples(PcmConverter(48000, 2, 48000, 1).convert(_pcm([10, 20, -4, 0]))) == [15, -2]
    # 5.1 → stereo: ön sol/sağ
    assert _samples(PcmConverter(48000, 6, 48000, 2).convert(_pcm([1, 2, 3, 4, 5, 6]))) == [1, 2]


def test_converter_rate_keeps_duration_over_many_chunks():
    # 44,1 kHz mono 10 ms'lik parçalar → 48 kHz stereo: 10 saniyede kayma olmamalı
    c = PcmConverter(44100, 1, 48000, 2)
    total = 0
    for i in range(1000):
        chunk = _pcm([(i * 441 + k) % 2000 - 1000 for k in range(441)])
        total += len(c.convert(chunk)) // 4
    assert abs(total - 480000) <= 2


def test_converter_rate_interpolates_smoothly():
    # doğrusal rampa, yarıya indirilince yine rampa kalmalı
    c = PcmConverter(48000, 1, 24000, 1)
    out = _samples(c.convert(_pcm(list(range(0, 960, 2)))))
    assert out[:5] == [0, 4, 8, 12, 16]


def test_watcher_detects_change():
    ids = iter(["A", "A", "B", "B"])
    w = DefaultDeviceWatcher(interval=0.01, probe=lambda: next(ids, "B"))
    w.start()
    assert w.changed.wait(2)
    assert w.current == "B"
    w.stop()


def test_watcher_ignores_errors_and_none():
    calls = []

    def probe():
        calls.append(1)
        if len(calls) == 2:
            raise OSError("geçici")
        return None if len(calls) > 2 else "A"

    w = DefaultDeviceWatcher(interval=0.01, probe=probe)
    w.start()
    end = time.monotonic() + 3  # yük altında iş parçacığı geç çalışabilir: sabit süre değil, koşul bekle
    while len(calls) <= 3 and time.monotonic() < end:
        threading.Event().wait(0.01)
    w.stop()
    assert not w.changed.is_set() and len(calls) > 3


# --- mikrofon seviyesi ve sessize alma -----------------------------------------


def test_mic_chain_has_meter_and_volume():
    plan = _plan(system_audio=True, pipe_path=r"\\.\pipe\x", mic="Mik")
    graph = build_command(RecordOptions(), plan, FF, Path("o.mp4"), base=1000.0)
    graph = graph[graph.index("-filter_complex") + 1]
    assert "[2:a]astats=metadata=1" in graph and "volume@mic=1," in graph
    assert graph.count("volume@mic") == 1  # sistem sesinde yok


def test_mic_mute_and_level_with_real_ffmpeg(tmp_path):
    """Recorder'ın stdin/stderr tesisatı gerçek bir FFmpeg süreciyle (mikrofon yerine sinüs)."""
    import subprocess
    import time

    from ekran.ffmpeg import FFmpegNotFound, find_ffmpeg
    from ekran.recorder.engine import MIC_METER, CapturePlan, Recorder

    try:
        ff = find_ffmpeg()
    except FFmpegNotFound:
        pytest.skip("FFmpeg yok")
    out = tmp_path / "m.wav"
    rec = Recorder.__new__(Recorder)
    rec.plan = CapturePlan(backend="gdigrab", encoder="libx264", fps=15, mic="sahte")
    rec._q_sent = False
    rec._stdin_lock = threading.Lock()
    rec.mic_level, rec.mic_muted = None, False
    rec._stop_at = None
    rec._proc = subprocess.Popen(
        [str(ff), "-hide_banner", "-y", "-loglevel", "info", "-re", "-f", "lavfi",
         "-i", "sine=f=440:r=48000", "-filter_complex", f"[0:a]{MIC_METER},volume@mic=1[a]",
         "-map", "[a]", "-t", "3", str(out)],
        stdin=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    rec._stderr_chunks = []
    t = threading.Thread(target=rec._drain_stderr, daemon=True)
    t.start()
    end = time.monotonic() + 5
    while rec.mic_level is None and time.monotonic() < end:
        time.sleep(0.05)
    assert rec.mic_level is not None and -30 < rec.mic_level < -10  # sinüs ≈ -21 dBFS
    time.sleep(0.8)
    assert rec.set_mic_muted(True) and rec.mic_muted
    rec._proc.wait(15)
    t.join(5)
    log = b"".join(rec._stderr_chunks)
    assert b"Parsed_ametadata" not in log  # seviye satırları günlüğe yığılmıyor
    r = subprocess.run([str(ff), "-hide_banner", "-i", str(out), "-af",
                        "silencedetect=n=-60dB:d=0.3", "-f", "null", "-"],
                       capture_output=True, text=True, check=False)
    starts = [float(x.split("silence_start: ")[1]) for x in r.stderr.splitlines() if "silence_start" in x]
    assert starts and 0.5 < starts[0] < 2.5
    assert not rec.set_mic_muted(False)  # süreç bitti


def test_bar_mic_chip(qapp):
    from ekran.ui.overlay import RecordingBar

    bar = RecordingBar("Ctrl+Shift+R")
    toggles = []
    bar.mic_toggled.connect(lambda: toggles.append(1))
    bar.set_audio(True, True)
    bar.set_mic_level(-6.0)
    assert bar.mic_chip.meter.level > 0.85
    bar.set_mic_level(None)
    assert bar.mic_chip.meter.level < 0.85  # yavaş düşer
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    bar.show()
    QTest.mouseClick(bar.mic_chip, Qt.LeftButton)
    assert toggles == [1]
    bar.set_mic_muted(True)
    assert bar.mic_chip.text.text() == "Sessiz"
    bar.close()


# --- saate bağlı ses (ağır yükte ses kaybı) --------------------------------------------


class _Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def test_pacer_pads_when_audio_stalls():
    from ekran.recorder.audio import Pacer

    clock = _Clock()
    p = Pacer(1000, 2, slack=0.25, clock=clock)    # 4000 bayt/sn
    assert p.fit(bytes(400)) == bytes(400)          # 0,1 sn ses, saatin önünde ama payın içinde
    clock.now += 0.3
    assert p.padding() == b""                       # 0,2 sn geride: pay içinde, dokunma
    clock.now += 0.5                                # 0,7 sn geride
    pad = p.padding()
    assert len(pad) == 4000 * 0.8 - 400 and set(pad) == {0} and len(pad) % 4 == 0
    assert p.sent == 3200 and p.padded == 2800
    assert p.padding() == b""


def test_pacer_drops_audio_running_ahead():
    from ekran.recorder.audio import Pacer

    clock = _Clock()
    p = Pacer(1000, 2, slack=0.25, clock=clock)
    p.padding()  # saati başlat
    clock.now += 1.0
    out = p.fit(bytes(8000))                        # 2 sn birikmiş ses, 1 sn geçti
    assert len(out) == 4000 + 1000                  # saat + 0,25 sn pay
    assert p.dropped == 3000 and len(out) % 4 == 0
    assert p.fit(bytes(40)) == b""                  # hâlâ önde
    clock.now += 0.5
    assert len(p.fit(bytes(4000))) == 2000


def test_pacer_keeps_frames_whole():
    from ekran.recorder.audio import Pacer

    clock = _Clock()
    p = Pacer(48000, 2, slack=0.0, clock=clock)
    p.padding()
    clock.now += 0.0123457
    assert len(p.padding()) % 4 == 0
    assert len(p.fit(bytes(4 * 1000))) % 4 == 0


def test_slow_loopback_gets_filled(monkeypatch):
    """Saniyede ~1000 örnek veren aygıt: kanala yine gerçek zamanlı ses gider."""
    import threading

    from ekran.recorder import audio

    written = []

    class Pipe:
        def write(self, data):
            written.append(len(data))

    class Stream:
        def __init__(self):
            self.t0 = time.monotonic()
            self.given = 0

        def get_read_available(self):
            return int((time.monotonic() - self.t0) * 1000) - self.given

        def read(self, n, exception_on_overflow=False):
            self.given += n
            return bytes(4 * n)

        def stop_stream(self):
            pass

        def close(self):
            pass

    class PA:
        paWASAPI = 13
        paInt16 = 8
        paContinue = 0

        class PyAudio:
            def get_default_wasapi_loopback(self):
                return {"defaultSampleRate": 48000, "maxInputChannels": 2, "index": 1}

            def get_host_api_info_by_type(self, _):
                return {"defaultOutputDevice": 0}

            def get_device_info_by_index(self, _):
                return {"maxOutputChannels": 2, "defaultSampleRate": 48000, "index": 0}

            def open(self, **kw):
                return Stream()

            def terminate(self):
                pass

    import sys as _sys
    monkeypatch.setitem(_sys.modules, "pyaudiowpatch", PA)
    dev = audio.LoopbackDevice("Hoparlör", 1, 48000, 2)
    ls = audio.LoopbackStream(dev, "kanal")
    ls._pipe = Pipe()
    ls.pacer.start_at = time.monotonic()
    t = threading.Thread(target=ls._capture, args=(threading.Event(),))
    t.start()
    time.sleep(1.0)
    ls._stop.set()
    t.join(2)
    secs = sum(written) / (48000 * 4)
    assert 0.6 < secs < 1.3, secs               # ~1 sn ses (gelen yalnız ~0,02 sn)
    assert ls.pacer.padded > 0


def test_stderr_lines_split_on_carriage_return():
    import io

    from ekran.recorder.engine import _lines

    data = b"Input #0\nframe=  1 time=00:00:00.10\rframe=  2 time=00:00:00.20\rPress [q]\n" + b"x" * 5000
    assert list(_lines(io.BytesIO(data))) == [
        b"Input #0\n", b"frame=  1 time=00:00:00.10\r", b"frame=  2 time=00:00:00.20\r", b"Press [q]\n",
        b"x" * 5000]


def test_duration_counts_from_input_open():
    import io

    from ekran.recorder.engine import Recorder

    rec = Recorder.__new__(Recorder)
    rec._stop_at, rec._q_sent, rec.mic_level = 0.3, False, None
    rec._timer_cancel = threading.Event()
    rec._stderr_chunks = []
    sent = []
    rec._send_quit = lambda: sent.append(time.monotonic())

    class P:
        stderr = io.BytesIO(b"ffmpeg version x\nInput #0, gdigrab, from 'desktop':\n  Duration: N/A\n")

    rec._proc = P()
    t0 = time.monotonic()
    rec._drain_stderr()
    assert rec._timer_cancel.is_set() and rec._stop_at is None and not sent
    end = time.monotonic() + 3
    while not sent and time.monotonic() < end:
        time.sleep(0.02)
    assert len(sent) == 1 and 0.25 < sent[0] - t0 < 1.5  # yük altında geç uyanabilir


# --- durdurmadan önce ilk ses verisini bekleme -------------------------------

def _stream():
    return audio.LoopbackStream(audio.LoopbackDevice("x", 1, 48000, 2), "pipe")


def test_wait_first_data_returns_when_audio_starts():
    import threading
    import time

    s = _stream()
    s._thread = threading.Thread(target=time.sleep, args=(0.5,))
    s._thread.start()
    threading.Timer(0.1, lambda: setattr(s, "bytes_written", 10)).start()
    t0 = time.monotonic()
    assert s.wait_first_data(3)
    assert time.monotonic() - t0 < 1.5


def test_wait_first_data_gives_up_on_error_or_dead_thread():
    import time

    s = _stream()
    s.error = "aygıt yok"
    t0 = time.monotonic()
    assert not s.wait_first_data(5)
    assert time.monotonic() - t0 < 1  # zaman aşımını beklemeden çıkar
    s2 = _stream()  # iş parçacığı hiç başlamadı
    assert not s2.wait_first_data(5)


def test_wait_first_data_times_out():
    import threading
    import time

    s = _stream()
    s._thread = threading.Thread(target=time.sleep, args=(0.6,))
    s._thread.start()
    t0 = time.monotonic()
    assert not s.wait_first_data(0.2)
    assert 0.15 < time.monotonic() - t0 < 0.6


def test_silence_primed_when_no_audio_arrives():
    class Pipe:
        def __init__(self):
            self.data = b""

        def write(self, d):
            self.data += d

    s = audio.LoopbackStream(audio.LoopbackDevice("x", 1, 48000, 2), "pipe")
    s._pipe = Pipe()
    assert s.wait_first_data(0.1)  # iş parçacığı yok: beklemeden sessizlik yazar
    assert len(s._pipe.data) == 2 * 2 * 48000 // 5
    assert not any(s._pipe.data)
    s.wait_first_data(0.1)  # ikinci çağrı tekrar yazmaz
    assert len(s._pipe.data) == 2 * 2 * 48000 // 5


def test_portaudio_open_close_are_serialized():
    """PyAudio açma/kapama kilitli olmalı: eşzamanlı çağrılar iç içe girmesin (yerel çökme önlemi)."""
    import threading
    import time

    active = []
    overlap = []

    class FakePA:
        def PyAudio(self):
            if active:
                overlap.append(1)
            active.append(1)
            time.sleep(0.05)
            active.pop()

            class P:
                def terminate(self_inner):
                    if active:
                        overlap.append(1)
                    active.append(1)
                    time.sleep(0.05)
                    active.pop()

            return P()

    pa = FakePA()

    def work():
        audio._pa_close(audio._pa_open(pa))

    ths = [threading.Thread(target=work) for _ in range(4)]
    for th in ths:
        th.start()
    for th in ths:
        th.join()
    assert not overlap
