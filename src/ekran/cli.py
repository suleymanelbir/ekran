"""Komut satırı: `ekran doctor`, `ekran record ...`, `ekran share DOSYA`, `ekran gif DOSYA`,
`ekran trim DOSYA --start 2 --end 1:30`."""

from __future__ import annotations

import argparse
import sys
import time

from ekran import __version__
from ekran.config import Settings
from ekran.ffmpeg import FFmpegNotFound, find_ffmpeg, version
from ekran.i18n import t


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
        print(t(f"FFmpeg: YOK - {e}", f"FFmpeg: MISSING - {e}"))
        ok = False
    try:
        import PySide6

        print(f"PySide6 {PySide6.__version__}")
    except ImportError:
        print(t("PySide6: YOK", "PySide6: MISSING"))
        ok = False
    print(t(f"Kayıt klasörü: {Settings().output_dir}", f"Recordings folder: {Settings().output_dir}"))

    from ekran.recorder import probe

    print(t("Monitörler:", "Monitors:"))
    for m in probe.list_monitors():
        if exe:
            err = probe.ddagrab_error(str(exe), m.adapter, m.output)
            dda = (t("ddagrab çalışıyor", "ddagrab works") if err is None
                   else t(f"ddagrab YOK ({err})", f"ddagrab MISSING ({err})"))
        else:
            dda = "?"
        tag = t(" (birincil)", " (primary)") if m.primary else ""
        print(t(
            f"  [{m.index}] {m.width}x{m.height} @ {m.x},{m.y}{tag} - "
            f"kart {m.adapter}: {m.adapter_name} - {dda}",
            f"  [{m.index}] {m.width}x{m.height} @ {m.x},{m.y}{tag} - "
            f"adapter {m.adapter}: {m.adapter_name} - {dda}",
        ))
    if exe:
        print(t(f"Kodlayıcı: {probe.pick_encoder(exe)}", f"Encoder: {probe.pick_encoder(exe)}"))

    from ekran.recorder import audio

    lb = audio.loopback_device()
    print(t(f"Sistem sesi: {lb.name} ({lb.rate} Hz, {lb.channels} kanal)",
            f"System audio: {lb.name} ({lb.rate} Hz, {lb.channels} channels)") if lb
          else t("Sistem sesi: YOK", "System audio: MISSING"))
    mics = audio.dshow_audio_devices(str(exe)) if exe else ()
    if mics:
        chosen = audio.pick_mic(str(exe))
        print(t("Mikrofonlar:", "Microphones:"))
        for m in mics:
            print(f"  {'*' if m == chosen else ' '} {m}")
    else:
        print(t("Mikrofon: YOK", "Microphone: MISSING"))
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
        print(t(f"Başlığında {text!r} geçen pencere yok. Açık pencereler:",
                f"No window with {text!r} in its title. Open windows:"), file=sys.stderr)
        for title in titles[:15]:
            print(f"  {title}", file=sys.stderr)
    elif found != text:
        print(t(f"Pencere: {found}", f"Window: {found}"))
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
        print(t(f"Kayıt: {rec.output}", f"Recording: {rec.output}"))
        where = (t(f", kart {p.adapter} çıkış {p.output}", f", adapter {p.adapter} output {p.output}")
                 if p.backend == "ddagrab" else "")
        print(t(f"Yakalama: {p.backend}{where}, {p.fps} kare/sn, kodlayıcı: {p.encoder}",
                f"Capture: {p.backend}{where}, {p.fps} fps, encoder: {p.encoder}"))
        sources = ([t("sistem sesi", "system audio")] if p.system_audio else []) + (
            [t(f"mikrofon ({p.mic})", f"microphone ({p.mic})")] if p.mic else [])
        print(t(f"Ses: {', '.join(sources) if sources else 'yok'}",
                f"Audio: {', '.join(sources) if sources else 'none'}"))
        for w in rec.warnings:
            print(t(f"UYARI: {w}", f"WARNING: {w}"), file=sys.stderr)
        rec.start()
        if opts.duration:
            print(t(f"{opts.duration:g} saniye kaydediliyor...", f"Recording for {opts.duration:g} seconds..."))
            result = rec.wait(timeout=opts.duration + 30)
        else:
            print(t("Kaydediliyor. Durdurmak için Ctrl+C.", "Recording. Press Ctrl+C to stop."))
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
    print(t(
        f"Bitti: {result.path} ({size_mb:.1f} MB, {result.frames} kare, "
        f"atlanan {result.dropped}, tekrarlanan {result.duplicated})",
        f"Done: {result.path} ({size_mb:.1f} MB, {result.frames} frames, "
        f"dropped {result.dropped}, duplicated {result.duplicated})",
    ))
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
        print(t("Paylaşım hedefi ayarlı değil: --url ver ya da tepsi uygulamasında "
                "Ayarlar → Paylaşım'dan gir.",
                "No share target set: pass --url or set one in the tray app under "
                "Settings → Sharing."), file=sys.stderr)
        return 2
    last = [-1]

    def progress(sent: int, total: int) -> None:
        pct = sent * 100 // max(1, total)
        if pct // 10 != last[0]:
            last[0] = pct // 10
            print(f"  %{pct}", flush=True)

    print(t(f"Gönderiliyor ({share.SHARE_TARGETS[settings.share_target]}): {path}",
            f"Sending ({share.SHARE_TARGETS[settings.share_target]}): {path}"))
    try:
        result = share.upload(settings, path, duration, progress)
    except share.ShareError as e:
        print(t(f"Gönderilemedi: {e}", f"Send failed: {e}"), file=sys.stderr)
        return 1
    print(t("Gönderildi", "Sent") + (f": {result.link}" if result.link else "."))
    return 0


def cmd_share(args: argparse.Namespace) -> int:
    from pathlib import Path

    path = Path(args.file)
    if not path.is_file():
        print(t(f"Dosya yok: {path}", f"File not found: {path}"), file=sys.stderr)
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
        print(t(f"GIF yapılamadı: {e}", f"Could not make GIF: {e}"), file=sys.stderr)
        return 1
    print(f"GIF: {gif} ({gif.stat().st_size / 1_048_576:.1f} MB)")
    return 0


def cmd_guide(args: argparse.Namespace) -> int:
    from pathlib import Path

    from ekran.convert import ConvertError
    from ekran.guide import build_guide

    try:
        index = build_guide(Path(args.file), Path(args.output) if args.output else None,
                            speech_model=args.model if args.speech else None, language=args.language)
    except (ConvertError, FFmpegNotFound, OSError) as e:
        print(t(f"Rehber yapılamadı: {e}", f"Could not make the guide: {e}"), file=sys.stderr)
        return 1
    print(t(f"Rehber: {index}", f"Guide: {index}"))
    return 0


def cmd_speech_model(args: argparse.Namespace) -> int:
    from ekran import transcribe

    model = transcribe.MODELS[args.model]
    if transcribe.model_ready(args.model):
        print(transcribe.model_path(args.model))
        return 0
    print(t(f"İndiriliyor: {model.file} ({model.megabytes} MB)…", f"Downloading {model.file} ({model.megabytes} MB)…"),
          file=sys.stderr)
    try:
        path = transcribe.download_model(args.model)
    except transcribe.TranscribeError as e:
        print(e, file=sys.stderr)
        return 1
    print(path)
    return 0


def parse_time(text: str) -> float:
    """"90", "1:30", "1:30.5", "0:01:30" → saniye."""
    parts = text.strip().split(":")
    if not 1 <= len(parts) <= 3 or not all(parts):
        raise argparse.ArgumentTypeError(t(f"Geçersiz süre: {text}", f"Invalid time: {text}"))
    try:
        total = 0.0
        for part in parts:
            total = total * 60 + float(part)
    except ValueError:
        raise argparse.ArgumentTypeError(t(f"Geçersiz süre: {text}", f"Invalid time: {text}")) from None
    if total < 0:
        raise argparse.ArgumentTypeError(t(f"Geçersiz süre: {text}", f"Invalid time: {text}"))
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
        print(t(f"Kırpılamadı: {e}", f"Could not trim: {e}"), file=sys.stderr)
        return 1
    print(t(f"Kırpıldı: {out}", f"Trimmed: {out}"))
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
                print(t(f"Monitör {args.monitor} yok (numaralar: ekran doctor)",
                        f"No monitor {args.monitor} (numbers: ekran doctor)"), file=sys.stderr)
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
        print(t(f"Ekran görüntüsü alınamadı: {e}", f"Could not take screenshot: {e}"), file=sys.stderr)
        return 1
    print(t(f"Kaydedildi: {out}", f"Saved: {out}"))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ekran", description=t("Açık kaynak ekran kaydedici", "Open source screen recorder"))
    p.add_argument("--version", action="version", version=f"ekran {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    d = sub.add_parser("doctor", help=t("Ortamı denetle (FFmpeg, monitörler, kodlayıcı)", "Check the environment (FFmpeg, monitors, encoder)"))
    d.set_defaults(func=cmd_doctor)

    r = sub.add_parser("record", help=t("Ekranı kaydet", "Record the screen"))
    r.add_argument("-o", "--output", help=t("Çıktı dosyası", "Output file"))
    r.add_argument(
        "--fps", type=int, default=None,
        help=t("Kare/sn (varsayılan: ddagrab 30, gdigrab 15)", "Frames/sec (default: ddagrab 30, gdigrab 15)"),
    )
    r.add_argument("--duration", type=float, help=t("Saniye; verilmezse Ctrl+C ile durur", "Seconds; if omitted, stop with Ctrl+C"))
    target = r.add_mutually_exclusive_group()
    target.add_argument(
        "--fullscreen", action="store_true", help=t("Birincil monitörün tamamı (varsayılan)", "Whole primary monitor (default)")
    )
    target.add_argument(
        "--monitor", type=int, metavar="N",
        help=t("N numaralı monitörün tamamı (numaralar: ekran doctor)", "Whole monitor number N (numbers: ekran doctor)"),
    )
    target.add_argument("--window", metavar=t("BAŞLIK", "TITLE"),
                        help=t("Başlığına göre pencere (tam başlık ya da bir parçası)",
                               "Window by title (full title or part of it)"))
    target.add_argument(
        "--region", metavar=t("X,Y,G,Y", "X,Y,W,H"),
        help=t("Alan: x,y,genişlik,yükseklik (masaüstü koordinatı)", "Area: x,y,width,height (desktop coordinates)"),
    )
    r.add_argument(
        "--backend", choices=["auto", "ddagrab", "gdigrab"], default="auto",
        help=t("Yakalama yöntemi (auto: ddagrab, olmazsa gdigrab)", "Capture method (auto: ddagrab, else gdigrab)"),
    )
    r.add_argument(
        "--encoder", default="auto",
        help="auto | h264_nvenc | h264_qsv | h264_amf | libx264",
    )
    r.add_argument(
        "--audio", choices=["none", "mic", "system", "both"], default="system",
        help=t("Ses: none (yok), mic (mikrofon), system (sistem sesi, varsayılan), both (ikisi)",
               "Audio: none, mic (microphone), system (system audio, default), both"),
    )
    r.add_argument(
        "--mic", metavar=t("AD", "NAME"),
        help=t("Mikrofon adı (varsayılan: Windows'un varsayılanı; liste: ekran doctor)",
               "Microphone name (default: Windows default; list: ekran doctor)"),
    )
    r.add_argument("--share", action="store_true",
                   help=t("Kayıt bitince videoyu paylaş (hedef: ayarlar; --url verilirse o webhook)",
                          "Share the video when recording ends (target: settings; --url gives a webhook)"))
    _share_args(r)
    r.set_defaults(func=cmd_record)

    s = sub.add_parser("share", help=t("Bir videoyu paylaş (ayarlardaki hedef ya da --url ile webhook)",
                                        "Share a video (target from settings, or a webhook with --url)"))
    s.add_argument("file", metavar=t("DOSYA", "FILE"))
    _share_args(s)
    s.set_defaults(func=cmd_share)

    from ekran.convert import GIF_FPS, GIF_MAX_WIDTH

    g = sub.add_parser("gif", help=t("Videodan GIF üret", "Make a GIF from a video"))
    g.add_argument("file", metavar=t("DOSYA", "FILE"))
    g.add_argument("-o", "--output", help=t("Çıktı (varsayılan: videonun yanında .gif)", "Output (default: .gif next to the video)"))
    g.add_argument("--fps", type=int, default=GIF_FPS, help=t(f"Kare/sn (varsayılan {GIF_FPS})", f"Frames/sec (default {GIF_FPS})"))
    g.add_argument("--width", type=int, default=GIF_MAX_WIDTH,
                   help=t(f"En fazla genişlik, piksel (varsayılan {GIF_MAX_WIDTH}; büyütmez)",
                         f"Max width in pixels (default {GIF_MAX_WIDTH}; never upscales)"))
    g.set_defaults(func=cmd_gif)

    gd = sub.add_parser("guide", help=t("Kayıttaki tıklamalardan adım adım rehber üret (HTML + Markdown)",
                                        "Make a step-by-step guide from the clicks in a recording (HTML + Markdown)"))
    gd.add_argument("file", metavar=t("DOSYA", "FILE"))
    gd.add_argument("-o", "--output", help=t("Klasör (varsayılan: videonun yanında <ad>_rehber)",
                                                "Folder (default: <name>_guide next to the video)"))
    gd.add_argument("--speech", action="store_true",
                    help=t("Konuşmayı yazıya dök ve adımların altına yaz (önce: ekran-cli speech-model)",
                           "Transcribe speech into the step descriptions (first: ekran-cli speech-model)"))
    gd.add_argument("--model", choices=("base", "small"), default="base",
                    help=t("Konuşma modeli (varsayılan: base)", "Speech model (default: base)"))
    gd.add_argument("--language", choices=("auto", "tr", "en"), default="auto",
                    help=t("Konuşmanın dili (varsayılan: auto)", "Spoken language (default: auto)"))
    gd.set_defaults(func=cmd_guide)

    sm = sub.add_parser("speech-model", help=t("Yazıya dökme modelini indir (bir kez)",
                                               "Download the speech model (once)"))
    sm.add_argument("model", nargs="?", choices=("base", "small"), default="base")
    sm.set_defaults(func=cmd_speech_model)

    sh = sub.add_parser("shot", help=t("Ekran görüntüsü al (PNG)", "Take a screenshot (PNG)"))
    sh.add_argument("-o", "--output", help=t("PNG dosyası (varsayılan: ayarlardaki klasör ve ad kalıbı)",
                                                "PNG file (default: folder and name pattern from settings)"))
    where = sh.add_mutually_exclusive_group()
    where.add_argument("--monitor", type=int, metavar="N", help=t("N numaralı monitör (varsayılan: birincil)", "Monitor number N (default: primary)"))
    where.add_argument("--region", metavar=t("X,Y,G,Y", "X,Y,W,H"),
                       help=t("Alan: x,y,genişlik,yükseklik", "Area: x,y,width,height"))
    where.add_argument("--all", action="store_true", help=t("Bütün monitörler tek görüntüde", "All monitors in one image"))
    sh.set_defaults(func=cmd_shot)

    tr = sub.add_parser("trim", help=t("Videonun başını / sonunu kes (yeni dosya yazar)", "Cut the start / end of a video (writes a new file)"))
    tr.add_argument("file", metavar=t("DOSYA", "FILE"))
    tr.add_argument("--start", type=parse_time, default=0.0, help=t("Başlangıç (ör. 2, 1:05.5)", "Start (e.g. 2, 1:05.5)"))
    tr.add_argument("--end", type=parse_time, help=t("Bitiş (varsayılan: videonun sonu)", "End (default: end of video)"))
    tr.add_argument("--cut-end", type=parse_time,
                    help=t("Sondan kesilecek süre (--end yerine)", "Time to cut from the end (instead of --end)"))
    tr.add_argument("-o", "--output", help=t("Çıktı (varsayılan: <ad>_kirpik.mp4)", "Output (default: <name>_kirpik.mp4)"))
    tr.set_defaults(func=cmd_trim)
    return p


def _share_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--url", help=t("Webhook adresi (varsayılan: ayarlardaki)", "Webhook URL (default: from settings)"))
    p.add_argument("--token", default=None,
                   help=t("Authorization belirteci (varsayılan: ayarlardaki; boş vermek kapatır)",
                          "Authorization token (default: from settings; empty turns it off)"))


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
