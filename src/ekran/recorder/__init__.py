"""Kayıt motoru: FFmpeg komutunu kurar, süreci başlatır/durdurur.

Arayüzden bağımsızdır; hem CLI hem tepsi uygulaması bunu kullanır.
"""

from ekran.recorder.engine import (
    CapturePlan,
    Recorder,
    RecorderError,
    RecordOptions,
    RecordResult,
    Region,
    build_command,
    default_output,
)
from ekran.recorder.probe import Monitor, list_monitors

__all__ = [
    "CapturePlan",
    "Monitor",
    "RecordOptions",
    "RecordResult",
    "Recorder",
    "RecorderError",
    "Region",
    "build_command",
    "default_output",
    "list_monitors",
]
