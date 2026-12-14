"""Ekran görüntüsü: seçilen alanın tek karesi PNG olarak.

FFmpeg gdigrab ile alınır; kayıtla aynı fiziksel (sanal masaüstü) koordinatları kullanır,
yani alan ve monitör seçimi kayıttakiyle aynı sonucu verir. Fare imleci görüntüye girmez.
"""

from __future__ import annotations

from pathlib import Path

from ekran.convert import ConvertError, run_ffmpeg
from ekran.i18n import t
from ekran.recorder.engine import Region

__all__ = ["ConvertError", "default_shot_path", "shot_command", "take_screenshot"]


def shot_command(region: Region | None, out: Path) -> list[str]:
    """`region` None ise tüm sanal masaüstü (bütün monitörler)."""
    cmd = ["-f", "gdigrab", "-draw_mouse", "0", "-framerate", "30"]  # 1 yazılırsa gdigrab ~7 sn bekliyor
    if region is not None:
        cmd += ["-offset_x", str(region.x), "-offset_y", str(region.y),
                "-video_size", f"{region.width}x{region.height}"]
    return [*cmd, "-i", "desktop", "-frames:v", "1", "-update", "1", str(out)]


def default_shot_path(settings) -> Path:
    from ekran import naming

    return naming.unique(settings.output_dir / f"{naming.stem_for(settings.name_template)}.png")


def take_screenshot(region: Region | None, out: Path, ffmpeg: Path | None = None) -> Path:
    if region is not None and (region.width < 2 or region.height < 2):
        raise ConvertError(t("Alan çok küçük.", "The area is too small."))
    out.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(shot_command(region, out), None, ffmpeg=ffmpeg)
    if not out.is_file() or out.stat().st_size == 0:
        raise ConvertError(t("Ekran görüntüsü yazılamadı.", "Could not save the screenshot."))
    return out
