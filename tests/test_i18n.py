"""Arayüz dili seçimi."""

from __future__ import annotations

import pytest

from ekran import i18n
from ekran.config import Settings


@pytest.fixture
def restore_lang(monkeypatch):
    yield monkeypatch
    i18n.set_language(None)


def test_env_wins(restore_lang):
    restore_lang.setenv("EKRAN_LANG", "en")
    assert i18n.resolve("tr") == "en"
    restore_lang.setenv("EKRAN_LANG", "")
    assert i18n.resolve("tr") == "tr"
    assert i18n.resolve("auto") in i18n.LANGUAGES


def test_t_follows_language(restore_lang):
    i18n.set_language("en")
    assert i18n.t("Ayarlar", "Settings") == "Settings"
    i18n.set_language("tr")
    assert i18n.t("Ayarlar", "Settings") == "Ayarlar"


def test_language_setting_saved(tmp_path):
    Settings(language="en").save(tmp_path)
    assert Settings.load(tmp_path).language == "en"
    (tmp_path / "ayarlar.json").write_text('{"language": "fr"}', encoding="utf-8")
    assert Settings.load(tmp_path).language == "auto"
