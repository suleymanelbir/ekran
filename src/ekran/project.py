"""Proje bilgileri: bağlantılar ve "Diğer projelerimiz" listesi.

İçerik src/ekran/data/projects.json dosyasındadır; uygulama onu yalnız diskten okur,
internetten hiçbir şey çekmez. Kurucunun son sayfası ve README de aynı dosyadan beslenir.

Metinlerin isteğe bağlı İngilizceleri `<alan>_en` adıyla durur (title_en, description_en,
slogan_en, text_en, link_text_en). `lang` verilmezse arayüz dili kullanılır; İngilizce alan
yoksa Türkçesine düşülür. README ve kurucu Türkçe kalsın diye onlar lang="tr" vermeli.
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


def _text(d: dict, key: str, lang: str) -> str:
    """Kullanıcıya görünen metin: lang "en" ise `<key>_en`, boşsa Türkçesi."""
    return (_str(d, f"{key}_en") if lang == "en" else "") or _str(d, key)


def _dict(d: dict, key: str) -> dict:
    v = d.get(key)
    return v if isinstance(v, dict) else {}


def _lang(lang: str | None) -> str:
    if lang is None:
        from ekran.i18n import language

        return language()
    return lang


def parse_projects(data: object, lang: str | None = None) -> ProjectInfo:
    """JSON içeriğini doğrula; bozuk ya da eksik alanlar atlanır. lang None: arayüz dili."""
    lang = _lang(lang)
    if not isinstance(data, dict):
        return ProjectInfo()
    groups = []
    for g in data.get("groups") or []:
        if not isinstance(g, dict) or not _str(g, "title"):
            continue
        items = tuple(
            OtherProject(_str(p, "name"), _text(p, "description", lang), _str(p, "url"))
            for p in g.get("projects") or []
            if isinstance(p, dict) and _str(p, "name")
        )
        groups.append(ProjectGroup(_text(g, "title", lang), items))
    dev, inst = _dict(data, "developer"), _dict(data, "installer")
    return ProjectInfo(
        github=_str(_dict(data, "app"), "github"),
        developer=Developer(_str(dev, "name"), _str(dev, "web"), _str(dev, "github"),
                            _text(dev, "slogan", lang)),
        installer=InstallerLink(_text(inst, "text", lang), _text(inst, "link_text", lang), _str(inst, "url")),
        groups=tuple(groups),
    )


def load_projects(path: Path = PROJECTS_FILE, lang: str | None = None) -> ProjectInfo:
    """lang None: arayüz dili ("tr" / "en")."""
    return _load_projects(path, _lang(lang))


@lru_cache(maxsize=4)
def _load_projects(path: Path, lang: str) -> ProjectInfo:
    try:
        return parse_projects(json.loads(path.read_text(encoding="utf-8")), lang)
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
