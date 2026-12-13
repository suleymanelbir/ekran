from pathlib import Path

import pytest

from ekran import cli, ffmpeg


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["--version"])
    assert e.value.code == 0
    assert "ekran" in capsys.readouterr().out


def test_env_override_wins(monkeypatch, tmp_path):
    fake = tmp_path / ffmpeg.EXE
    fake.write_bytes(b"")
    monkeypatch.setenv("EKRAN_FFMPEG", str(fake))
    assert ffmpeg.find_ffmpeg() == fake


def test_not_found(monkeypatch):
    monkeypatch.delenv("EKRAN_FFMPEG", raising=False)
    monkeypatch.setattr(ffmpeg, "candidates", lambda: [Path("yok/ffmpeg.exe")])
    with pytest.raises(ffmpeg.FFmpegNotFound):
        ffmpeg.find_ffmpeg()
