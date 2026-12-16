# ruff: noqa: E501
"""The System page in the dashboard look (settings_ui_p_system.py): its rows are registry rows, it parses in every language, within the row budget."""

from __future__ import annotations

import re
import shutil
import subprocess

import pytest

from maipai_body import settings_ui_p_system
from maipai_bot_host import i18n
from maipai_bot_host.settings_ui import render_page

JS = settings_ui_p_system.JS


@pytest.mark.parametrize("code", list(i18n.SUPPORTED))
def test_the_page_script_holds_the_system_views(code: str) -> None:
    page = render_page(code).decode()
    assert "PAGE2.system=async v=>" in page
    for key in ("system/phone",):
        assert f"DETAIL['{key}']=" in page, key


def test_the_page_script_parses_in_every_language() -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    for code in i18n.SUPPORTED:
        script = re.search(r"<script>([\s\S]*)</script>", render_page(code).decode())
        assert script is not None
        result = subprocess.run([node, "--check", "/dev/stdin"], input=script.group(1), capture_output=True, text=True)
        assert result.returncode == 0, (code, result.stderr)


def test_keep_running_asks_before_posting_and_only_shows_when_installable():
    assert "svc&&svc.can_install?rowEl(" in JS
    assert "if(!await confirmBox(" in JS
    assert JS.index("confirmBox(") < JS.index("api('/api/reachy-mini/service/keep-running',{confirm:true})")
    assert "SYSOUT.textContent=m" in JS and "if(!r.ok)toast(m,'bad')" in JS
    assert "if(!SYSOUT.isConnected){nav('system','');return}" in JS and JS.index("if(!SYSOUT.isConnected)") < JS.index("confirmBox("), "a search hit opens the page instead of acting"


def test_the_support_link_opens_the_sponsor_page_in_a_new_tab():
    from tests.settings_page_js import page_js

    js = page_js()
    assert "SPONSOR='https://github.com/sponsors/JesseWebDotCom'" in js
    assert "h('a',{href:SPONSOR,target:'_blank',rel:'noopener noreferrer'},'GitHub Sponsors')" in js


def test_phone_link_handles_disabled_error_and_enabled_states():
    assert "if(!r.ok)" in JS and "if(!d.enabled)" in JS
    assert "qrEl(d.url,T('phone.title'))" in JS
    assert "overflow-wrap:anywhere;text-align:center'},d.url" in JS
    assert "location.href='/health'" in JS
    assert chr(0x2014) not in JS
