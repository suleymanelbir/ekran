"""Komut satırı: `ekran doctor`, `ekran record ...`."""

from __future__ import annotations

import argparse
import sys
import time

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
    from pathlib import Path

    from ekran.recorder import Recorder, RecorderError, RecordOptions, Region

    try:
        region = Region.parse(args.region) if args.region else None
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    opts = RecordOptions(
        output=Path(args.output) if args.output else None,
        fps=args.fps,
        duration=args.duration,
        region=region,
        window=args.window,
        backend=args.backend,
        encoder=args.encoder,
    )
    try:
        rec = Recorder(opts)
        print(f"Kayıt: {rec.output}")
        print(f"Yakalama: {rec.backend}, kodlayıcı: {rec.encoder}")
        for w in rec.warnings:
            print(f"UYARI: {w}", file=sys.stderr)
        rec.start()
        if opts.duration:
            print(f"{opts.duration:g} saniye kaydediliyor...")
            result = rec.wait(timeout=opts.duration + 30)
        else:
            print("Kaydediliyor. Durdurmak için Ctrl+C.")
            try:
                while rec.running:
                    time.sleep(0.2)
                result = rec.wait()
            except KeyboardInterrupt:
                result = rec.stop()
    except (RecorderError, FFmpegNotFound) as e:
        print(e, file=sys.stderr)
        return 1
    size_mb = result.path.stat().st_size / 1_048_576
    print(
        f"Bitti: {result.path} ({size_mb:.1f} MB, {result.frames} kare, "
        f"atlanan {result.dropped}, tekrarlanan {result.duplicated})"
    )
    return 0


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
    target.add_argument(
        "--fullscreen", action="store_true", help="Birincil monitörün tamamı (varsayılan)"
    )
    r.add_argument(
        "--backend", choices=["auto", "ddagrab", "gdigrab"], default="auto",
        help="Yakalama yöntemi (auto: ddagrab, olmazsa gdigrab)",
    )
    r.add_argument(
        "--encoder", default="auto",
        help="auto | h264_nvenc | h264_qsv | h264_amf | libx264",
    )
    target.add_argument("--window", metavar="BAŞLIK", help="Başlığa göre pencere")
    target.add_argument("--region", metavar="X,Y,G,Y", help="Alan: x,y,genişlik,yükseklik")
    r.set_defaults(func=cmd_record)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
