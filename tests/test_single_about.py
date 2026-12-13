import os
import subprocess
import sys
import uuid
from pathlib import Path

from ekran.project import (
    ProjectInfo,
    licenses_dir,
    load_projects,
    parse_projects,
    projects_markdown,
)


def test_server_name_is_per_user_and_stable():
    from ekran.ui.single import server_name

    assert server_name() == server_name()
    assert server_name().startswith("ekran-")
    assert server_name("x") != server_name()


def test_second_instance_wakes_first(qapp, wait_until):
    from ekran.ui.single import SingleInstance

    name = f"ekran-test-{uuid.uuid4().hex[:8]}"
    first = SingleInstance(name)
    assert first.acquire() is True
    hits = []
    first.activated.connect(lambda: hits.append(1))

    # İkinci kopya ayrı süreçte (gerçekte de öyle): haber verip açılmamalı
    code = (
        "from PySide6.QtCore import QCoreApplication; a = QCoreApplication([]); "
        "from ekran.ui.single import SingleInstance; "
        f"raise SystemExit(0 if SingleInstance({name!r}).acquire() else 3)"
    )
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).parents[1] / "src")}
    child = subprocess.Popen([sys.executable, "-c", code], env=env)
    assert wait_until(lambda: child.poll() is not None and hits == [1], timeout=15)
    assert child.returncode == 3

    first.release()
    third = SingleInstance(name)
    assert third.acquire() is True  # ilk kopya kapandı: yeniden alınabilir
    third.release()


def test_projects_json_loads_in_order():
    info = load_projects()
    assert [g.title for g in info.groups] == [
        "Belediye çözümleri", "Kurumsal güvenlik", "Ücretsiz uygulamalar",
    ]
    assert [p.name for p in info.groups[1].projects] == [
        "Veilo Messenger", "Voltbox", "Gateway", "Axon", "Radar",
    ]
    assert all(p.url.startswith("https://") and p.description for g in info.groups for p in g.projects)
    assert info.developer.web == "https://veilo.tr/"
    assert info.installer.url == "https://kentnabzi.veilo.tr/mobil-uygulamalar/"
    # Cepte bir prototip: metinde "resmi" geçmemeli
    assert "resmi" not in info.groups[0].projects[0].description.lower()


def test_parse_projects_skips_bad_entries():
    info = parse_projects({"groups": [{"title": "A", "projects": [{"name": ""}, {"name": "x"}, 5]},
                                      {"projects": []}, "z"]})
    assert [(g.title, [p.name for p in g.projects]) for g in info.groups] == [("A", ["x"])]
    assert parse_projects([]) == ProjectInfo()


def test_readme_section_matches_json():
    readme = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")
    assert readme.rstrip().endswith(projects_markdown(load_projects()).rstrip()), (
        "README eski: python installer/make_assets.py --readme"
    )


def test_about_dialog_contents(qapp):
    from PySide6.QtWidgets import QLabel

    from ekran import __version__
    from ekran.ui.about import AboutDialog

    info = load_projects()
    dlg = AboutDialog(info)
    labels = dlg.findChildren(QLabel)
    texts = " ".join(w.text() for w in labels)
    assert __version__ in texts and "MIT" in texts
    assert "Diğer projelerimiz" in texts
    for g in info.groups:
        for p in g.projects:
            assert p.name in texts and p.description in texts
            assert f'href="{p.url}"' in texts
    # bağlantılar yalnız tıklanınca açılır; pencere ağ modülü kullanmaz
    assert all(lb.openExternalLinks() for lb in labels if "href=\"http" in lb.text())
    dlg.deleteLater()


def test_display_url():
    from ekran.ui.about import display_url

    assert display_url("https://www.veilo.tr/") == "veilo.tr"
    assert display_url("https://play.google.com/store/apps/details?id=x") == "Google Play"
    assert display_url("https://github.com/suleymanelbir") == "github.com/suleymanelbir"


def test_licenses_dir_has_license():
    assert (licenses_dir() / "LICENSE").is_file()
