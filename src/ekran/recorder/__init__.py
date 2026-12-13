"""Kayıt motoru: FFmpeg komutunu kurar, süreci başlatır/durdurur.

Arayüzden bağımsızdır; hem CLI hem tepsi uygulaması bunu kullanır.
"""

from ekran.recorder.engine import (
    Recorder,
    RecorderError,
    RecordOptions,
    RecordResult,
    Region,
    build_command,
    default_output,
)

__all__ = [
    "RecordOptions",
    "RecordResult",
    "Recorder",
    "RecorderError",
    "Region",
    "build_command",
    "default_output",
]
