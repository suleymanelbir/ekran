"""Proje bilgileri: bağlantılar ve "Diğer projelerimiz" listesi.

İçerik src/ekran/data/projects.json dosyasındadır; uygulama onu yalnız diskten okur,
internetten hiçbir şey çekmez. Kurucunun son sayfası ve README de aynı dosyadan beslenir.
"""

from __future__ import annotations

import json
import logging
import sys
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

log = logging.getLogger(__name__)

APP_NAME = "ekran"
LICENSE_NAME = "MIT"
PROJECTS_FILE = Path(__file__).resolve().parent / "data" / "projects.json"


@dataclass(frozen=True)
class OtherProject:
    name: str
    description: str
    url: str = ""


@dataclass(frozen=True)
class ProjectGroup:
    title: str
    projects: tuple[OtherProject, ...]


@dataclass(frozen=True)
class Developer:
    name: str = ""
    web: str = ""
    github: str = ""
    slogan: str = ""


@dataclass(frozen=True)
class InstallerLink:
    text: str = ""
    link_text: str = ""
    url: str = ""


@dataclass(frozen=True)
class ProjectInfo:
    github: str = ""
    developer: Developer = field(default_factory=Developer)
    installer: InstallerLink = field(default_factory=InstallerLink)
    groups: tuple[ProjectGroup, ...] = ()


def _str(d: dict, key: str) -> str:
    v = d.get(key, "")
    return v.strip() if isinstance(v, str) else ""


def _dict(d: dict, key: str) -> dict:
    v = d.get(key)
    return v if isinstance(v, dict) else {}


def parse_projects(data: object) -> ProjectInfo:
    """JSON içeriğini doğrula; bozuk ya da eksik alanlar atlanır."""
    if not isinstance(data, dict):
        return ProjectInfo()
    groups = []
    for g in data.get("groups") or []:
        if not isinstance(g, dict) or not _str(g, "title"):
            continue
        items = tuple(
            OtherProject(_str(p, "name"), _str(p, "description"), _str(p, "url"))
            for p in g.get("projects") or []
            if isinstance(p, dict) and _str(p, "name")
        )
        groups.append(ProjectGroup(_str(g, "title"), items))
    dev, inst = _dict(data, "developer"), _dict(data, "installer")
    return ProjectInfo(
        github=_str(_dict(data, "app"), "github"),
        developer=Developer(*(_str(dev, k) for k in ("name", "web", "github", "slogan"))),
        installer=InstallerLink(*(_str(inst, k) for k in ("text", "link_text", "url"))),
        groups=tuple(groups),
    )


@lru_cache(maxsize=1)
def load_projects(path: Path = PROJECTS_FILE) -> ProjectInfo:
    try:
        return parse_projects(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        log.warning("Proje listesi okunamadı: %s", path, exc_info=True)
        return ProjectInfo()


def projects_markdown(info: ProjectInfo) -> str:
    """README'deki "Diğer projelerimiz" bölümü."""
    dev = info.developer
    lines = ["## Diğer projelerimiz", ""]
    if dev.name:
        links = " · ".join(f"[{u.split('//')[-1].rstrip('/')}]({u})" for u in (dev.web, dev.github) if u)
        lines.append(f"**{dev.name}** — {links}" if links else f"**{dev.name}**")
        if dev.slogan:
            lines += ["", f"_{dev.slogan}_"]
        lines.append("")
    for g in info.groups:
        lines += [f"### {g.title}", ""]
        for p in g.projects:
            name = f"[{p.name}]({p.url})" if p.url else p.name
            lines.append(f"- **{name}**: {p.description}" if p.description else f"- **{name}**")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def app_dir() -> Path:
    """Paketlenmişse exe'nin klasörü, değilse proje kökü."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def licenses_dir() -> Path:
    """Lisans metinleri: pakette <uygulama>/licenses, geliştirmede proje kökü."""
    folder = app_dir() / "licenses"
    return folder if folder.is_dir() else app_dir()
