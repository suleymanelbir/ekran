"""Gizli ayarların diskte şifreli tutulması (DPAPI)."""

from __future__ import annotations

import json
import sys

import pytest

from ekran import secret
from ekran.config import Settings

win = pytest.mark.skipif(sys.platform != "win32", reason="DPAPI yalnız Windows'ta")


@win
def test_roundtrip_unicode():
    stored = secret.protect("Bearer çok+gizli/ğüşİ")
    assert stored.startswith("dpapi:") and "gizli" not in stored
    assert secret.unprotect(stored) == "Bearer çok+gizli/ğüşİ"


def test_empty_and_plain_values():
    assert secret.protect("") == ""
    assert secret.unprotect("eski-düz-metin") == "eski-düz-metin"


@win
def test_garbage_decrypts_to_empty():
    assert secret.unprotect("dpapi:bm90LWEtcmVhbC1ibG9i") == ""
    assert secret.unprotect("dpapi:%%%") == ""


@win
def test_settings_file_never_holds_plain_secret(tmp_path):
    Settings(webhook_token="tok-123", s3_secret_key="sk/456", s3_access_key="AK").save(tmp_path)
    raw = (tmp_path / "ayarlar.json").read_text(encoding="utf-8")
    assert "tok-123" not in raw and "sk/456" not in raw
    data = json.loads(raw)
    assert data["webhook_token"].startswith("dpapi:") and data["s3_access_key"] == "AK"
    s = Settings.load(tmp_path)
    assert (s.webhook_token, s.s3_secret_key) == ("tok-123", "sk/456")


def test_old_plain_settings_still_load(tmp_path):
    (tmp_path / "ayarlar.json").write_text(
        json.dumps({"webhook_token": "eski", "s3_secret_key": "eski-sk"}), encoding="utf-8")
    s = Settings.load(tmp_path)
    assert (s.webhook_token, s.s3_secret_key) == ("eski", "eski-sk")


@win
def test_unreadable_secret_becomes_empty(tmp_path):
    (tmp_path / "ayarlar.json").write_text(
        json.dumps({"webhook_token": "dpapi:AAAA", "webhook_url": "https://x"}), encoding="utf-8")
    s = Settings.load(tmp_path)
    assert s.webhook_token == "" and s.webhook_url == "https://x"
