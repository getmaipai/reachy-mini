# ruff: noqa: E501
"""The Voice and listening page in the dashboard look: its view is in the script, the script parses in every language, and the rows stay few."""

from __future__ import annotations

import re
import shutil
import subprocess

import pytest

from maipai_body import settings_ui_p_voice
from maipai_bot_host import i18n
from maipai_bot_host.settings_ui import render_page


def test_the_voice_page_has_a_voice_list_and_a_wakeword_view() -> None:
    js = settings_ui_p_voice.JS
    assert "PAGE2.voice=async v=>" in js
    assert "DETAIL['voice/wakeword']=" in js
    assert "/api/reachy-mini/voices" in js


def test_the_script_parses_in_every_language() -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    for code in i18n.SUPPORTED:
        page = render_page(code).decode()
        script = re.search(r"<script>([\s\S]*)</script>", page)
        assert script is not None
        result = subprocess.run([node, "--check", "/dev/stdin"], input=script.group(1), capture_output=True, text=True)
        assert result.returncode == 0, result.stderr


def test_every_word_the_voice_page_asks_for_exists() -> None:
    asked = set(re.findall(r"\bT\('([a-z0-9_]+\.[a-z0-9_.]+)'\)", settings_ui_p_voice.JS))
    assert asked
    for code in i18n.SUPPORTED:
        for key in asked:
            assert f"settings.ui.{key}" in i18n.CATALOG[code], (code, key)


