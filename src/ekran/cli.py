"""Komut satırı: `ekran doctor`, `ekran record ...`, `ekran share DOSYA`, `ekran gif DOSYA`,
`ekran trim DOSYA --start 2 --end 1:30`."""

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
    exe = None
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

    from ekran.recorder import probe

    print("Monitörler:")
    for m in probe.list_monitors():
        if exe:
            err = probe.ddagrab_error(str(exe), m.adapter, m.output)
            dda = "ddagrab çalışıyor" if err is None else f"ddagrab YOK ({err})"
        else:
            dda = "?"
        tag = " (birincil)" if m.primary else ""
        print(
            f"  [{m.index}] {m.width}x{m.height} @ {m.x},{m.y}{tag} - "
            f"kart {m.adapter}: {m.adapter_name} - {dda}"
        )
    if exe:
        print(f"Kodlayıcı: {probe.pick_encoder(exe)}")

    from ekran.recorder import audio

    lb = audio.loopback_device()
    print(f"Sistem sesi: {lb.name} ({lb.rate} Hz, {lb.channels} kanal)" if lb else "Sistem sesi: YOK")
    mics = audio.dshow_audio_devices(str(exe)) if exe else ()
    if mics:
        chosen = audio.pick_mic(str(exe))
        print("Mikrofonlar:")
        for m in mics:
            print(f"  {'*' if m == chosen else ' '} {m}")
    else:
        print("Mikrofon: YOK")
    return 0 if ok else 1


def resolve_window(text: str, titles: list[str]) -> str | None:
    """Tam başlık varsa o; yoksa başlığında `text` geçen ilk pencere (büyük/küçük harf fark etmez)."""
    if text in titles:
        return text
    low = text.casefold()
    return next((t for t in titles if low in t.casefold()), None)


def _window_title(text: str) -> str | None:
    try:
        from ekran.ui.window import list_windows

        titles = [w.title for w in list_windows() if w.title]
    except Exception:  # noqa: BLE001 - listelenemezse verilen başlıkla dene
        return text
    found = resolve_window(text, titles)
    if found is None:
        print(f"Başlığında {text!r} geçen pencere yok. Açık pencereler:", file=sys.stderr)
        for t in titles[:15]:
            print(f"  {t}", file=sys.stderr)
    elif found != text:
        print(f"Pencere: {found}")
    return found


def cmd_record(args: argparse.Namespace) -> int:
    from pathlib import Path

    from ekran.recorder import Recorder, RecorderError, RecordOptions, Region

    try:
        region = Region.parse(args.region) if args.region else None
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    window = args.window
    if window:
        window = _window_title(window)
        if window is None:
            return 2
    if args.output:
        output = Path(args.output)
    else:
        # -o yoksa ayarlardaki kayıt klasörü ve dosya adı kalıbı
        from ekran.config import Settings
        from ekran.recorder.engine import default_output

        output = default_output(Settings.load())
    opts = RecordOptions(
        output=output,
        fps=args.fps,
        duration=args.duration,
        monitor=args.monitor,
        region=region,
        window=window,
        backend=args.backend,
        encoder=args.encoder,
        audio=args.audio,
        mic_device=args.mic,
    )
    try:
        rec = Recorder(opts)
        p = rec.plan
        print(f"Kayıt: {rec.output}")
        where = f", kart {p.adapter} çıkış {p.output}" if p.backend == "ddagrab" else ""
        print(f"Yakalama: {p.backend}{where}, {p.fps} kare/sn, kodlayıcı: {p.encoder}")
        sources = (["sistem sesi"] if p.system_audio else []) + ([f"mikrofon ({p.mic})"] if p.mic else [])
        print(f"Ses: {', '.join(sources) if sources else 'yok'}")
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
    if args.share:
        duration = result.frames / result.plan.fps if result.frames else None
        return _share(result.path, duration, args.url, args.token)
    return 0


def _share(path, duration: float | None, url: str | None, token: str | None) -> int:
    import dataclasses

    from ekran import share

    settings = Settings.load()
    if url:  # komut satırından adres: webhook'a gönder
        settings = dataclasses.replace(settings, share_target="webhook", webhook_url=url,
                                       webhook_token=settings.webhook_token if token is None else token)
    elif token is not None:
        settings.webhook_token = token
    settings.share_enabled = True
    if not share.ready(settings):
        print("Paylaşım hedefi ayarlı değil: --url ver ya da tepsi uygulamasında "
              "Ayarlar → Paylaşım'dan gir.", file=sys.stderr)
        return 2
    last = [-1]

    def progress(sent: int, total: int) -> None:
        pct = sent * 100 // max(1, total)
        if pct // 10 != last[0]:
            last[0] = pct // 10
            print(f"  %{pct}", flush=True)

    print(f"Gönderiliyor ({share.SHARE_TARGETS[settings.share_target]}): {path}")
    try:
        result = share.upload(settings, path, duration, progress)
    except share.ShareError as e:
        print(f"Gönderilemedi: {e}", file=sys.stderr)
        return 1
    print("Gönderildi" + (f": {result.link}" if result.link else "."))
    return 0


def cmd_share(args: argparse.Namespace) -> int:
    from pathlib import Path

    path = Path(args.file)
    if not path.is_file():
        print(f"Dosya yok: {path}", file=sys.stderr)
        return 2
    return _share(path, None, args.url, args.token)


def cmd_gif(args: argparse.Namespace) -> int:
    from pathlib import Path

    from ekran.convert import ConvertError, make_gif

    last = [-1]

    def progress(pct: int) -> None:
        if pct // 10 != last[0]:
            last[0] = pct // 10
            print(f"  %{pct}", flush=True)

    try:
        gif = make_gif(Path(args.file), Path(args.output) if args.output else None,
                       fps=args.fps, max_width=args.width, progress=progress)
    except (ConvertError, FFmpegNotFound) as e:
        print(f"GIF yapılamadı: {e}", file=sys.stderr)
        return 1
    print(f"GIF: {gif} ({gif.stat().st_size / 1_048_576:.1f} MB)")
    return 0


def parse_time(text: str) -> float:
    """"90", "1:30", "1:30.5", "0:01:30" → saniye."""
    parts = text.strip().split(":")
    if not 1 <= len(parts) <= 3 or not all(parts):
        raise argparse.ArgumentTypeError(f"Geçersiz süre: {text}")
    try:
        total = 0.0
        for part in parts:
            total = total * 60 + float(part)
    except ValueError:
        raise argparse.ArgumentTypeError(f"Geçersiz süre: {text}") from None
    if total < 0:
        raise argparse.ArgumentTypeError(f"Geçersiz süre: {text}")
    return total


def cmd_trim(args: argparse.Namespace) -> int:
    from pathlib import Path

    from ekran.convert import ConvertError, probe, trim_video

    src = Path(args.file)
    try:
        end = args.end
        if end is None:
            end = probe(src).duration or 0.0
            if args.cut_end:
                end -= args.cut_end
        out = trim_video(src, args.start, end, Path(args.output) if args.output else None)
    except (ConvertError, FFmpegNotFound, OSError) as e:
        print(f"Kırpılamadı: {e}", file=sys.stderr)
        return 1
    print(f"Kırpıldı: {out}")
    return 0


def cmd_shot(args: argparse.Namespace) -> int:
    from pathlib import Path

    from ekran.convert import ConvertError
    from ekran.recorder import Region, probe
    from ekran.screenshot import default_shot_path, take_screenshot

    try:
        if args.region:
            region = Region.parse(args.region)
        elif args.all:
            region = None
        else:
            mons = probe.list_monitors()
            if args.monitor is not None and not 0 <= args.monitor < len(mons):
                print(f"Monitör {args.monitor} yok (numaralar: ekran doctor)", file=sys.stderr)
                return 2
            m = mons[args.monitor or 0] if mons else None
            region = Region(m.x, m.y, m.width, m.height) if m else None
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    out = Path(args.output) if args.output else default_shot_path(Settings.load())
    try:
        take_screenshot(region, out)
    except (ConvertError, FFmpegNotFound, OSError) as e:
        print(f"Ekran görüntüsü alınamadı: {e}", file=sys.stderr)
        return 1
    print(f"Kaydedildi: {out}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ekran", description="Açık kaynak ekran kaydedici")
    p.add_argument("--version", action="version", version=f"ekran {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    d = sub.add_parser("doctor", help="Ortamı denetle (FFmpeg, monitörler, kodlayıcı)")
    d.set_defaults(func=cmd_doctor)

    r = sub.add_parser("record", help="Ekranı kaydet")
    r.add_argument("-o", "--output", help="Çıktı dosyası")
    r.add_argument(
        "--fps", type=int, default=None,
        help="Kare/sn (varsayılan: ddagrab 30, gdigrab 15)",
    )
    r.add_argument("--duration", type=float, help="Saniye; verilmezse Ctrl+C ile durur")
    target = r.add_mutually_exclusive_group()
    target.add_argument(
        "--fullscreen", action="store_true", help="Birincil monitörün tamamı (varsayılan)"
    )
    target.add_argument(
        "--monitor", type=int, metavar="N",
        help="N numaralı monitörün tamamı (numaralar: ekran doctor)",
    )
    target.add_argument("--window", metavar="BAŞLIK", help="Başlığına göre pencere (tam başlık ya da bir parçası)")
    target.add_argument(
        "--region", metavar="X,Y,G,Y", help="Alan: x,y,genişlik,yükseklik (masaüstü koordinatı)"
    )
    r.add_argument(
        "--backend", choices=["auto", "ddagrab", "gdigrab"], default="auto",
        help="Yakalama yöntemi (auto: ddagrab, olmazsa gdigrab)",
    )
    r.add_argument(
        "--encoder", default="auto",
        help="auto | h264_nvenc | h264_qsv | h264_amf | libx264",
    )
    r.add_argument(
        "--audio", choices=["none", "mic", "system", "both"], default="system",
        help="Ses: none (yok), mic (mikrofon), system (sistem sesi, varsayılan), both (ikisi)",
    )
    r.add_argument(
        "--mic", metavar="AD",
        help="Mikrofon adı (varsayılan: Windows'un varsayılanı; liste: ekran doctor)",
    )
    r.add_argument("--share", action="store_true",
                   help="Kayıt bitince videoyu paylaş (hedef: ayarlar; --url verilirse o webhook)")
    _share_args(r)
    r.set_defaults(func=cmd_record)

    s = sub.add_parser("share", help="Bir videoyu paylaş (ayarlardaki hedef ya da --url ile webhook)")
    s.add_argument("file", metavar="DOSYA")
    _share_args(s)
    s.set_defaults(func=cmd_share)

    from ekran.convert import GIF_FPS, GIF_MAX_WIDTH

    g = sub.add_parser("gif", help="Videodan GIF üret")
    g.add_argument("file", metavar="DOSYA")
    g.add_argument("-o", "--output", help="Çıktı (varsayılan: videonun yanında .gif)")
    g.add_argument("--fps", type=int, default=GIF_FPS, help=f"Kare/sn (varsayılan {GIF_FPS})")
    g.add_argument("--width", type=int, default=GIF_MAX_WIDTH,
                   help=f"En fazla genişlik, piksel (varsayılan {GIF_MAX_WIDTH}; büyütmez)")
    g.set_defaults(func=cmd_gif)

    sh = sub.add_parser("shot", help="Ekran görüntüsü al (PNG)")
    sh.add_argument("-o", "--output", help="PNG dosyası (varsayılan: ayarlardaki klasör ve ad kalıbı)")
    where = sh.add_mutually_exclusive_group()
    where.add_argument("--monitor", type=int, metavar="N", help="N numaralı monitör (varsayılan: birincil)")
    where.add_argument("--region", metavar="X,Y,G,Y", help="Alan: x,y,genişlik,yükseklik")
    where.add_argument("--all", action="store_true", help="Bütün monitörler tek görüntüde")
    sh.set_defaults(func=cmd_shot)

    t = sub.add_parser("trim", help="Videonun başını / sonunu kes (yeni dosya yazar)")
    t.add_argument("file", metavar="DOSYA")
    t.add_argument("--start", type=parse_time, default=0.0, help="Başlangıç (ör. 2, 1:05.5)")
    t.add_argument("--end", type=parse_time, help="Bitiş (varsayılan: videonun sonu)")
    t.add_argument("--cut-end", type=parse_time, help="Sondan kesilecek süre (--end yerine)")
    t.add_argument("-o", "--output", help="Çıktı (varsayılan: <ad>_kirpik.mp4)")
    t.set_defaults(func=cmd_trim)
    return p


def _share_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--url", help="Webhook adresi (varsayılan: ayarlardaki)")
    p.add_argument("--token", default=None,
                   help="Authorization belirteci (varsayılan: ayarlardaki; boş vermek kapatır)")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
