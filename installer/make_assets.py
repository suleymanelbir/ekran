"""Derleme yardımcıları: build/ekran.ico ve build/version_info.txt üretir.

Kullanım: python installer/make_assets.py <build klasörü>
Simge, tepsideki simgeyle aynıdır (theme.tray_icon), dosya olarak depoda tutulmaz.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PySide6.QtGui import QGuiApplication, QImage

from ekran import __version__


def numeric_version(v: str) -> tuple[int, int, int, int]:
    nums = [int(n) for n in re.findall(r"\d+", v.split("dev")[0])][:3]
    return (*nums, *([0] * (4 - len(nums))))  # type: ignore[return-value]


def write_icon(path: Path) -> None:
    from ekran.ui import theme

    # Qt'nin ICO yazıcısı tek görüntü yazar; Windows büyük boyutu küçültür
    img: QImage = theme.tray_icon(False).pixmap(256, 256).toImage()
    if not img.save(str(path), "ICO"):
        raise SystemExit(f"Simge yazılamadı: {path}")


def write_version(path: Path) -> None:
    v = numeric_version(__version__)
    path.write_text(
        f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={v}, prodvers={v}, mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('041F04B0', [
      StringStruct('ProductName', 'ekran'),
      StringStruct('FileDescription', 'ekran - ekran kaydedici'),
      StringStruct('FileVersion', '{__version__}'),
      StringStruct('ProductVersion', '{__version__}'),
      StringStruct('LegalCopyright', 'MIT Lisansı'),
    ])]),
    VarFileInfo([VarStruct('Translation', [0x041F, 1200])])
  ]
)
""",
        encoding="utf-8",
    )


README_HEADING = "## Diğer projelerimiz"


def update_readme(readme: Path) -> bool:
    """README'nin sonundaki "Diğer projelerimiz" bölümünü projects.json'dan yeniden yaz."""
    from ekran.project import load_projects, projects_markdown

    text = readme.read_text(encoding="utf-8")
    section = projects_markdown(load_projects(lang="tr"))  # README bölümü Türkçe
    head = text.split(README_HEADING)[0].rstrip() + "\n\n"
    new = head + section
    if new != text:
        readme.write_text(new, encoding="utf-8")
        return True
    return False


def write_installer_defines(path: Path) -> None:
    """Kurucunun son sayfası için projects.json'daki metin ve bağlantı (ISPP #define)."""
    from ekran.project import load_projects

    inst = load_projects(lang="tr").installer
    inst_en = load_projects(lang="en").installer
    gh = load_projects(lang="tr").github

    def q(s: str) -> str:
        return s.replace('"', "'")

    path.write_text(
        f'#define FinishText "{q(inst.text)}"\n'
        f'#define FinishLinkText "{q(inst.link_text)}"\n'
        f'#define FinishTextEn "{q(inst_en.text)}"\n'
        f'#define FinishLinkTextEn "{q(inst_en.link_text)}"\n'
        f'#define FinishURL "{q(inst.url)}"\n'
        f'#define GithubURL "{q(gh)}"\n',
        encoding="utf-8-sig",
    )


def main() -> int:
    if sys.argv[1:2] == ["--readme"]:
        readme = Path(__file__).resolve().parents[1] / "README.md"
        print("README güncellendi" if update_readme(readme) else "README zaten güncel")
        return 0
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "build")
    out.mkdir(parents=True, exist_ok=True)
    _app = QGuiApplication([])
    write_icon(out / "ekran.ico")
    write_version(out / "version_info.txt")
    write_installer_defines(out / "installer_links.iss")
    print(__version__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
