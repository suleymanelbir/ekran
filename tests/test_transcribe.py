"""Konuşmayı yazıya dökme: SRT, adımlara dağıtma, model indirme, rehber ve ayarlar bağlantısı."""

from __future__ import annotations

import subprocess

import pytest

from ekran import transcribe
from ekran.ffmpeg import FFmpegNotFound, find_ffmpeg
from ekran.transcribe import Segment

SRT = """1
00:00:00,500 --> 00:00:02,000
Önce ayarları açıyoruz.

2
00:00:02,400 --> 00:00:03,100
[Müzik]

3
00:00:04,000 --> 00:00:06,250
Sonra kaydet düğmesine
basıyoruz.
"""


try:
    FFMPEG = find_ffmpeg()
except FFmpegNotFound:
    FFMPEG = None


@pytest.fixture(scope="module")
def blue_clip(tmp_path_factory):
    if FFMPEG is None:
        pytest.skip("FFmpeg yok")
    path = tmp_path_factory.mktemp("konusma") / "anlatim.mp4"
    subprocess.run(
        [str(FFMPEG), "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
         "-i", "color=c=0x2060c0:size=640x360:rate=15:duration=2",
         "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(path)],
        check=True,
    )
    return path


def test_parse_and_format_srt():
    segs = transcribe.parse_srt(SRT)
    assert segs == [Segment(0.5, 2.0, "Önce ayarları açıyoruz."),
                    Segment(4.0, 6.25, "Sonra kaydet düğmesine basıyoruz.")]  # [Müzik] atılır
    assert transcribe.parse_srt(transcribe.format_srt(segs)) == segs
    assert transcribe.format_srt(segs).startswith("1\n00:00:00,500 --> 00:00:02,000\n")
    assert transcribe.parse_srt("") == []


def test_assign_to_steps():
    segs = [Segment(0.0, 1.0, "giriş"), Segment(2.0, 3.0, "bir"), Segment(4.6, 5.4, "iki"),
            Segment(9.0, 10.0, "son")]
    # adımlar 2.5 ve 5.0'da: girişten öncesi ilk adıma, tıklamadan hemen önce başlayan ikinciye
    assert transcribe.assign_to_steps(segs, [2.5, 5.0]) == ["giriş bir", "iki son"]
    assert transcribe.assign_to_steps(segs, []) == []
    # gerçek whisper çıktısı: üçüncü cümlenin başı sessizliğe kaymış (asıl başlangıç 12,5)
    real = [Segment(0.0, 3.4, "a"), Segment(6.5, 9.3, "b"), Segment(9.984, 16.214, "c")]
    assert transcribe.assign_to_steps(real, [2.0, 8.0, 14.0]) == ["a", "b", "c"]


def test_filter_path_escaping(tmp_path):
    cmd = transcribe.transcribe_command("ffmpeg", tmp_path / "v.mp4", tmp_path / "a'b,[c]" / "m.bin",
                                        tmp_path / "o.srt", "tr")
    af = cmd[cmd.index("-af") + 1]
    assert af.startswith("aresample=16000,whisper=model=")
    assert "language=tr" in af and "use_gpu=false" in af and "format=srt" in af
    # sürücü iki noktası ve özel karakterler kaçışlı; ters bölü yok
    assert "C\\\\:/" in af and r"a\\\'b\,\[c\]" in af
    assert "\\Users" not in af


def test_model_download_and_ready(tmp_path, monkeypatch):
    monkeypatch.setattr(transcribe, "model_dir", lambda: tmp_path / "modeller")
    src = tmp_path / "kaynak.bin"
    src.write_bytes(b"x" * 3000)
    monkeypatch.setitem(transcribe.MODELS, "base", transcribe.Model("base", "ggml-base.bin", 3000, "a", "b"))
    assert not transcribe.model_ready("base")
    seen = []
    path = transcribe.download_model("base", seen.append, url=src.as_uri())
    assert path.read_bytes() == b"x" * 3000 and transcribe.model_ready("base")
    assert seen[-1] == 100 and not list(path.parent.glob("*.part"))

    # boyutu tutmayan indirme kabul edilmez, yarım dosya kalmaz
    monkeypatch.setitem(transcribe.MODELS, "small", transcribe.Model("small", "ggml-small.bin", 9999, "a", "b"))
    with pytest.raises(transcribe.TranscribeError):
        transcribe.download_model("small", url=src.as_uri())
    assert not transcribe.model_ready("small") and not list(path.parent.glob("*.part"))


def test_transcribe_needs_model(tmp_path, monkeypatch):
    monkeypatch.setattr(transcribe, "model_dir", lambda: tmp_path)
    with pytest.raises(transcribe.TranscribeError, match="indirilmemiş"):
        transcribe.transcribe(tmp_path / "v.mp4")


def test_guide_with_speech(qapp, blue_clip, monkeypatch):
    from ekran import guide
    from ekran.steps import StepEvent, StepLog

    log = StepLog(lambda: 0.0)
    log.events = [StepEvent(0.5, "click", "left", 0.3, 0.3), StepEvent(1.5, "key", key="Ctrl + S")]
    log.save(blue_clip)
    calls = []

    def fake(video, model, language, ffmpeg, duration, progress=None):
        calls.append((model, language))
        progress(100)
        return [Segment(0.2, 1.0, "Ayarları aç."), Segment(1.4, 1.9, "Kaydet.")]

    monkeypatch.setattr(transcribe, "transcribe", fake)
    pct = []
    draft = guide.prepare_guide(blue_clip, progress=pct.append, speech_model="small", language="tr")
    assert calls == [("small", "tr")] and pct[-1] == 100 and max(pct[:2]) <= 50
    assert [s.note for s in draft.steps] == ["Ayarları aç.", "Kaydet."]
    assert (draft.out / "altyazi.srt").read_text(encoding="utf-8").count("-->") == 2
    page = guide.write_guide(draft).read_text(encoding="utf-8")
    assert '<div class="note"><p>Ayarları aç.</p></div>' in page

    # yazıya dökülemezse rehber yine çıkar, uyarı taşır
    def broken(*a, **k):
        raise transcribe.TranscribeError("model bozuk")

    monkeypatch.setattr(transcribe, "transcribe", broken)
    draft = guide.prepare_guide(blue_clip, speech_model="base")
    assert draft.warning == "model bozuk" and all(not s.note for s in draft.steps)
    assert not (draft.out / "altyazi.srt").exists()


def test_settings_speech_section(qapp, tmp_path, monkeypatch):
    from ekran.config import Settings
    from ekran.ui.settings import SettingsDialog

    monkeypatch.setattr(transcribe, "model_dir", lambda: tmp_path)
    dlg = SettingsDialog(Settings(record_steps=False, speech=True, speech_model="small"), has_mic=False, cameras=())
    assert not dlg.speech.isEnabled()                    # adım kaydı kapalıyken kullanılamaz
    dlg.record_steps.setChecked(True)
    assert dlg.speech.isEnabled() and dlg.speech_model.isEnabled()
    assert not dlg.speech_download.isHidden() and "MB" in dlg.speech_download.text()
    (tmp_path / "ggml-small.bin").write_bytes(b"")       # boyutu tutmayan dosya hazır sayılmaz
    dlg._update_speech()
    assert not dlg.speech_download.isHidden()
    dlg.speech_language.setCurrentIndex(dlg.speech_language.findData("tr"))
    dlg._save()
    s = dlg.result_settings
    assert (s.speech, s.speech_model, s.speech_language) == (True, "small", "tr")


def test_speech_settings_validated(tmp_path):
    import json

    from ekran.config import SETTINGS_FILE, Settings

    (tmp_path / SETTINGS_FILE).write_text(json.dumps(
        {"speech": True, "speech_model": "huge", "speech_language": "fr"}), encoding="utf-8")
    s = Settings.load(tmp_path)
    assert (s.speech, s.speech_model, s.speech_language) == (True, "base", "auto")
    s.speech_model, s.speech_language = "small", "tr"
    s.save(tmp_path)
    assert (Settings.load(tmp_path).speech_model, Settings.load(tmp_path).speech_language) == ("small", "tr")
