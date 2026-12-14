"""Videodan adım adım rehber: her tıklama/kısayol için işaretli ekran görüntüsü ve açıklama.

Girdi: video ve kayıtta yazılan `<video>.steps.json` (bkz. `ekran.steps`).
Çıktı: videonun yanında `<video>_rehber/` klasörü: `index.html` (videoyla birlikte, her adım
videonun o anına atlar), `rehber.md` ve `adim-01.jpg`, `adim-02.jpg`…
"""

from __future__ import annotations

import html
import logging
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from ekran import steps as steps_mod
from ekran.convert import _NO_WINDOW, ConvertError, probe
from ekran.ffmpeg import find_ffmpeg
from ekran.i18n import t
from ekran.steps import StepEvent

log = logging.getLogger(__name__)

DOUBLE_CLICK_S = 0.5      # aynı yere bu sürede ikinci tıklama: çift tıklama
DOUBLE_CLICK_DIST = 0.02  # alanın oranı olarak
MAX_WIDTH = 1280
MARK = 52                 # işaret halkasının boyu (kaynak piksel)


@dataclass
class Step:
    t: float
    kind: str                    # click | double | right | middle | key
    x: float | None = None
    y: float | None = None
    key: str = ""
    window: str = ""
    count: int = 1               # art arda aynı tuş (Tab ×3)
    image: str = ""
    name: str = ""               # tıklanan öğe ("Kaydet")
    role: str = ""               # button, menuitem, tab…
    text: str = ""               # düzenleme ekranında yazılan başlık (boşsa step_title)
    note: str = ""               # adımın altındaki açıklama (elle ya da konuşmanın dökümü)

    @property
    def title(self) -> str:
        return self.text.strip() or step_title(self)


@dataclass
class GuideDraft:
    """Görüntüleri çıkarılmış, sayfası henüz yazılmamış rehber (düzenleme ekranı bunu değiştirir)."""

    video: Path
    out: Path
    title: str
    steps: list[Step]
    warning: str = ""  # ör. konuşma yazıya dökülemedi (rehber yine çıkar)


def plan_steps(events: Sequence[StepEvent]) -> list[Step]:
    """Olayları rehber adımlarına çevir: çift tıklamaları ve yinelenen tuşları birleştir."""
    out: list[Step] = []
    for e in sorted(events, key=lambda e: e.t):
        prev = out[-1] if out else None
        if e.kind == "click":
            kind = {"right": "right", "middle": "middle"}.get(e.button, "click")
            if (prev and kind == "click" and prev.kind == "click" and e.t - prev.t <= DOUBLE_CLICK_S
                    and _near(prev, e)):
                prev.kind = "double"
                continue
            out.append(Step(e.t, kind, e.x, e.y, window=e.window, name=e.name, role=e.role))
        elif e.kind == "key":
            if prev and prev.kind == "key" and prev.key == e.key:
                prev.count += 1
                continue
            out.append(Step(e.t, "key", key=e.key, window=e.window))
    return out


def _near(a: Step, b: StepEvent) -> bool:
    if None in (a.x, a.y, b.x, b.y):
        return True
    return abs(a.x - b.x) <= DOUBLE_CLICK_DIST and abs(a.y - b.y) <= DOUBLE_CLICK_DIST


# öğe türü → (Türkçe yönelme hali, İngilizce ad): "“Kaydet” düğmesine tıkla" / "Click the “Save” button"
ROLE_WORDS = {
    "button": ("düğmesine", "button"),
    "menuitem": ("menü öğesine", "menu item"),
    "menu": ("menüsüne", "menu"),
    "link": ("bağlantısına", "link"),
    "tab": ("sekmesine", "tab"),
    "checkbox": ("onay kutusuna", "checkbox"),
    "radio": ("seçeneğine", "option"),
    "combobox": ("listesine", "list"),
    "dropdown": ("listesine", "list"),
    "listitem": ("öğesine", "item"),
    "treeitem": ("öğesine", "item"),
    "textbox": ("alanına", "field"),
    "cell": ("hücresine", "cell"),
    "slider": ("kaydırıcısına", "slider"),
}


def step_title(s: Step) -> str:
    if s.kind == "key":
        times = f" ×{s.count}" if s.count > 1 else ""
        if " + " in s.key:
            return t(f"{s.key} tuşlarına bas{times}", f"Press {s.key}{times}")
        return t(f"{s.key} tuşuna bas{times}", f"Press {s.key}{times}")
    verb = {
        "click": t("Tıkla", "Click"),
        "double": t("Çift tıkla", "Double-click"),
        "right": t("Sağ tıkla", "Right-click"),
        "middle": t("Orta tuşla tıkla", "Middle-click"),
    }[s.kind]
    if not s.name:
        return verb
    dative, noun = ROLE_WORDS.get(s.role, ("öğesine", ""))
    tr = f"“{s.name}” {dative} {verb.lower()}"
    en = f"{verb} the “{s.name}” {noun}".rstrip() if noun else f"{verb} “{s.name}”"
    return t(tr, en)


def format_time(sec: float) -> str:
    m, s = divmod(int(sec), 60)
    return f"{m}:{s:02d}"


def frame_command(ffmpeg: str, video: Path, dst: Path, s: Step,
                  size: tuple[int, int] | None) -> list[str]:
    """Adımın karesi; tıklamada tıklanan yere kırmızı halka."""
    filters = []
    if size and s.x is not None and s.y is not None:
        w, h = size
        cx, cy = round(s.x * w), round(s.y * h)
        for pad, color, thick in ((6, "white@0.9", 3), (0, "0xE5484D", 4)):
            side = MARK + 2 * pad
            filters.append(f"drawbox=x={cx - side // 2}:y={cy - side // 2}:w={side}:h={side}"
                           f":color={color}:t={thick}")
    filters.append(f"scale='min({MAX_WIDTH},iw)':-2")
    return [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{max(0.0, s.t):.3f}",
            "-i", str(video), "-frames:v", "1", "-vf", ",".join(filters), "-q:v", "3", str(dst)]


def guide_dir(video: Path) -> Path:
    return video.with_name(video.stem + t("_rehber", "_guide"))


def build_guide(
    video: Path,
    out_dir: Path | None = None,
    ffmpeg: Path | None = None,
    progress: Callable[[int], None] | None = None,
    speech_model: str | None = None,
    language: str = "auto",
) -> Path:
    """Rehberi düzenlemeden üret; `index.html` yolunu döndürür."""
    return write_guide(prepare_guide(video, out_dir, ffmpeg, progress, speech_model, language))


def prepare_guide(
    video: Path,
    out_dir: Path | None = None,
    ffmpeg: Path | None = None,
    progress: Callable[[int], None] | None = None,
    speech_model: str | None = None,
    language: str = "auto",
) -> GuideDraft:
    """Adımları çıkar ve her adımın işaretli ekran görüntüsünü yaz.

    `speech_model` verilirse konuşma yazıya dökülür: her adımın açıklamasına o adımda söylenenler
    yazılır, klasöre `altyazi.srt` konur.
    """
    side = steps_mod.sidecar(video)
    if not side.exists():
        raise ConvertError(t("Bu kayıtta adım bilgisi yok. Ayarlar'da \"Rehber için adımları kaydet\" "
                             "açıkken kaydedilen videolardan rehber çıkar.",
                             "This recording has no step data. Guides can be made from videos recorded "
                             "with \"Record steps for a guide\" turned on in Settings."))
    try:
        events = steps_mod.load(side)
    except (OSError, ValueError, TypeError) as e:
        raise ConvertError(t(f"Adım dosyası okunamadı: {e}", f"Couldn't read the step file: {e}")) from e
    exe = str(ffmpeg or find_ffmpeg())
    info = probe(video, Path(exe))
    size = (info.width, info.height) if info.width and info.height else None
    plan = [s for s in plan_steps(events) if info.duration is None or s.t <= info.duration]
    if not plan:
        raise ConvertError(t("Kayıtta rehbere girecek tıklama ya da kısayol yok.",
                             "The recording has no clicks or shortcuts for a guide."))

    out = out_dir or guide_dir(video)
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("adim-*.jpg"):
        old.unlink(missing_ok=True)
    warning = ""
    share = 0.5 if speech_model else 1.0  # ilerlemenin kareler için ayrılan payı
    for i, s in enumerate(plan, 1):
        s.image = f"adim-{i:02d}.jpg"
        r = subprocess.run(frame_command(exe, video, out / s.image, s, size),
                           check=False, capture_output=True, creationflags=_NO_WINDOW, timeout=60)
        if r.returncode != 0:
            raise ConvertError(r.stderr.decode("utf-8", "replace").strip()[-300:]
                               or t("Kare alınamadı.", "Could not get the frame."))
        if progress:
            progress(round(i * 100 * share / len(plan)))

    if speech_model:
        from ekran import transcribe

        try:
            segments = transcribe.transcribe(
                video, speech_model, language, Path(exe), info.duration,
                progress=(lambda p: progress(50 + p // 2)) if progress else None,
            )
        except transcribe.TranscribeError as e:  # yazıya dökülemese de rehber çıksın
            log.warning("Konuşma yazıya dökülemedi: %s", e)
            warning = str(e)
            segments = []
        srt = out / "altyazi.srt"
        if segments:
            srt.write_text(transcribe.format_srt(segments), encoding="utf-8")
            for s, note in zip(plan, transcribe.assign_to_steps(segments, [s.t for s in plan]), strict=True):
                s.note = note
        else:
            srt.unlink(missing_ok=True)

    return GuideDraft(video, out, video.stem, plan, warning)


def write_guide(draft: GuideDraft) -> Path:
    """Sayfayı yaz; silinen adımların görüntülerini kaldır. `index.html` yolunu döndürür."""
    if not draft.steps:
        raise ConvertError(t("Rehberde hiç adım kalmadı.", "The guide has no steps left."))
    out = draft.out
    used = {s.image for s in draft.steps}
    for old in out.glob("adim-*.jpg"):
        if old.name not in used:
            old.unlink(missing_ok=True)
    title = draft.title.strip() or draft.video.stem
    (out / "rehber.md").write_text(render_markdown(title, draft.steps), encoding="utf-8")
    index = out / "index.html"
    index.write_text(render_html(title, draft.steps, f"../{draft.video.name}"), encoding="utf-8")
    log.info("Rehber: %s (%d adım)", index, len(draft.steps))
    return index


def render_markdown(title: str, plan: Sequence[Step]) -> str:
    lines = [f"# {title}", "", t(f"{len(plan)} adım", f"{len(plan)} steps"), ""]
    for i, s in enumerate(plan, 1):
        lines.append(f"## {i}. {s.title}")
        meta = [format_time(s.t)]
        if s.window:
            meta.append(s.window)
        lines += ["", "_" + " · ".join(meta) + "_", ""]
        if s.note.strip():
            lines += [s.note.strip(), ""]
        lines += [f"![{i}]({s.image})", ""]
    return "\n".join(lines)


def render_html(title: str, plan: Sequence[Step], video_src: str) -> str:
    e = html.escape
    items = []
    for i, s in enumerate(plan, 1):
        window = f'<span class="win">{e(s.window)}</span>' if s.window else ""
        note = ""
        if s.note.strip():
            paras = "".join(f"<p>{e(p.strip())}</p>" for p in s.note.strip().split("\n\n") if p.strip())
            note = f'<div class="note">{paras}</div>'
        items.append(
            f'<li><div class="head"><span class="n">{i}</span><h2>{e(s.title)}</h2>'
            f'<button onclick="seek({s.t:.2f})">▶ {format_time(s.t)}</button></div>{window}{note}'
            f'<img src="{e(s.image)}" alt="{i}" loading="lazy"></li>'
        )
    lang = t("tr", "en")
    count = t(f"{len(plan)} adım", f"{len(plan)} steps")
    made = t("ekran ile kaydedildi", "Recorded with ekran")
    return f"""<!DOCTYPE html>
<html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<style>
:root {{ color-scheme: light dark; --bg:#f6f7f9; --card:#fff; --text:#1d2025; --muted:#646b75;
  --line:#e3e6ea; --accent:#e5484d; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg:#16181c; --card:#1f2228; --text:#e8eaed;
  --muted:#9aa1ab; --line:#2e323a; }} }}
* {{ box-sizing: border-box; }}
body {{ margin:0; font:16px/1.5 "Segoe UI", system-ui, sans-serif; background:var(--bg); color:var(--text); }}
main {{ max-width: 980px; margin: 0 auto; padding: 32px 20px 64px; }}
h1 {{ font-size: 26px; margin: 0 0 4px; }}
.sub {{ color: var(--muted); margin: 0 0 20px; }}
video {{ width:100%; border-radius:10px; background:#000; max-height: 60vh; }}
ol {{ list-style:none; padding:0; margin: 24px 0 0; display:grid; gap:18px; }}
li {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:16px; }}
.head {{ display:flex; align-items:center; gap:12px; }}
.n {{ flex:none; width:30px; height:30px; border-radius:50%; background:var(--accent); color:#fff;
  display:grid; place-items:center; font-weight:600; font-size:14px; }}
h2 {{ font-size:18px; margin:0; flex:1; }}
.win {{ display:block; color:var(--muted); font-size:14px; margin:4px 0 0 42px; }}
.note {{ margin:8px 0 0 42px; white-space:pre-line; }}
.note p {{ margin:0 0 6px; }}
button {{ font:inherit; font-size:14px; border:1px solid var(--line); background:transparent;
  color:var(--text); border-radius:8px; padding:4px 10px; cursor:pointer; }}
button:hover {{ border-color: var(--accent); }}
img {{ display:block; width:100%; margin-top:12px; border-radius:8px; border:1px solid var(--line); }}
footer {{ color:var(--muted); font-size:13px; margin-top:32px; }}
@media print {{ video, button {{ display:none; }} li {{ break-inside: avoid; }} }}
</style></head>
<body><main>
<h1>{e(title)}</h1>
<p class="sub">{count}</p>
<video id="v" src="{e(video_src)}" controls preload="metadata"></video>
<ol>
{chr(10).join(items)}
</ol>
<footer>{made}</footer>
</main>
<script>
const v = document.getElementById("v");
v.addEventListener("error", () => v.remove());
function seek(t) {{ if (!v.isConnected) return; v.currentTime = Math.max(0, t - 1); v.play();
  v.scrollIntoView({{behavior: "smooth", block: "start"}}); }}
</script>
</body></html>
"""
