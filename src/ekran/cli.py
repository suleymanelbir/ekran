"""Komut satırı: `ekran doctor`, `ekran record ...`."""

from __future__ import annotations

import argparse
import sys

from ekran import __version__
from ekran.config import Settings
from ekran.ffmpeg import FFmpegNotFound, find_ffmpeg, version


def cmd_doctor(_: argparse.Namespace) -> int:
    print(f"ekran {__version__}")
    print(f"Python {sys.version.split()[0]}")
    ok = True
    try:
        exe = find_ffmpeg()
        print(f"FFmpeg: {exe}")
        print(f"        {version(exe)}")
    except FFmpegNotFound as e:
        print(f"FFmpeg: YOK - {e}")
        ok = False
    try:
        import PySide6

        print(f"PySide6 {PySide6.__version__}")
    except ImportError:
        print("PySide6: YOK")
        ok = False
    print(f"Kayıt klasörü: {Settings().output_dir}")
    return 0 if ok else 1


def cmd_record(args: argparse.Namespace) -> int:
    print("Kayıt motoru henüz yazılmadı (yol haritası 1. adım).", file=sys.stderr)
    return 2


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ekran", description="Açık kaynak ekran kaydedici")
    p.add_argument("--version", action="version", version=f"ekran {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    d = sub.add_parser("doctor", help="Ortamı denetle (FFmpeg, PySide6, klasörler)")
    d.set_defaults(func=cmd_doctor)

    r = sub.add_parser("record", help="Ekranı kaydet")
    r.add_argument("-o", "--output", help="Çıktı dosyası")
    r.add_argument("--fps", type=int, default=30)
    r.add_argument("--duration", type=float, help="Saniye; verilmezse Ctrl+C ile durur")
    target = r.add_mutually_exclusive_group()
    target.add_argument("--fullscreen", action="store_true", help="Tüm ekran (varsayılan)")
    target.add_argument("--window", metavar="BAŞLIK", help="Başlığa göre pencere")
    target.add_argument("--region", metavar="X,Y,G,Y", help="Alan: x,y,genişlik,yükseklik")
    r.set_defaults(func=cmd_record)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
