# ruff: noqa: E501
"""The dashboard language (the language of the settings screen itself, not the robot's): a dropdown at the foot of the left navigation with a flag and the
language's own name, every supported language listed, machine drafts tagged, the choice kept per browser with the host default as the fallback, and a switch
that needs no reload. The language list is host/maipai_body/dashboard_languages.py; the picker is the shared dashlang module of maipai_bot_host.settings_ui."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest

from maipai_bot_host import dashboard_languages as dl
from maipai_bot_host import shell_style
from maipai_bot_host import i18n, i18n_dash, i18n_tier1

CHROME = shutil.which("google-chrome") or shutil.which("chromium") or next((p for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",) if Path(p).exists()), None)
needs_chrome = pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
NEW_WORDS = ("Home", "Who it is", "How it sounds", "How it acts", "Dashboard language", "Draft", "Type the six digits shown on the robot.", "About {n} minutes left.", "Less than 2 minutes left.", "Less than a minute left.")
REGIONAL = range(0x1F1E6, 0x1F1FF + 1)


def _entries() -> dict[str, dict[str, Any]]:
    return {e["code"]: e for e in dl.entries()}


# ---- the list ----


def test_every_supported_language_is_listed_once_in_the_catalog_order() -> None:
    assert [e["code"] for e in dl.entries()] == list(i18n.ALL_LANGUAGES)
    assert len(dl.entries()) == 13


@pytest.mark.parametrize("code", i18n.ALL_LANGUAGES)
def test_each_language_has_a_flag_and_its_own_name(code: str) -> None:
    entry = _entries()[code]
    assert len(entry["flag"]) == 2 and all(ord(c) in REGIONAL for c in entry["flag"]), f"{code}: the flag must be two regional indicator letters (an emoji flag, no picture file)"
    assert entry["native"].strip() and entry["native"][0].isupper()
    if code != "en":
        assert entry["native"] != "English"
    assert entry["label"] == f"{entry['flag']} {entry['native']}"  # never a flag alone
    if code in i18n_tier1.NATIVE:
        assert entry["native"] == i18n_tier1.NATIVE[code]


def test_the_six_languages_are_named_in_their_own_words() -> None:
    names = {c: e["native"] for c, e in _entries().items()}
    assert [names[c] for c in i18n.SUPPORTED] == ["English", "Español", "Français", "Deutsch", "Português", "Italiano"]


@pytest.mark.parametrize("code", i18n.ALL_LANGUAGES)
def test_each_language_has_its_dashboard_strings_or_is_marked_as_a_draft(code: str) -> None:
    entry = _entries()[code]
    assert entry["draft"] is (code in i18n_tier1.CODES)  # the tier 1 loader says which ones no native speaker has read
    words = i18n.catalog(code)
    keys = set(i18n_dash.EN)
    assert all(words.get(k, "").strip() for k in keys), f"{code}: dashboard words are missing"
    if not entry["draft"]:
        own = i18n_dash.CATALOGS[code]
        assert keys <= set(own), f"{code}: a language that is not a draft needs every dashboard word in i18n_dash.py, missing {sorted(keys - set(own))[:3]}"
    for word in NEW_WORDS:
        assert word in words and words[word].strip(), f"{code}: no translation for {word!r}"
        if code != "en" and word not in ("Home",):
            assert words[word] != i18n.CATALOG["en"][word] or len(word) <= 5, f"{code}: {word!r} is still English"


def test_the_nav_label_home_is_one_key_in_every_language() -> None:
    assert shell_style.HOME_LABEL == "Home" and shell_style.nav()[0][1] is shell_style.HOME_LABEL
    for code in i18n.ALL_LANGUAGES:
        assert i18n.CATALOG[code][shell_style.HOME_LABEL].strip(), code
    for code in ("es", "fr", "de", "pt", "it"):
        assert i18n.CATALOG[code]["Home"] != "Home", code


def test_machine_drafts_are_the_seven_tier_one_languages() -> None:
    assert sorted(c for c, e in _entries().items() if e["draft"]) == sorted(i18n_tier1.CODES)


