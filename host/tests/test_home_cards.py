"""The dashboard Home page shows the configured robot and its host pages."""

from maipai_bot_host import shell_style

from maipai_body import settings_ui_p_home as home
from maipai_body import settings_ui_p_system as system
from maipai_body import settings_ui_p_voice as voice
from maipai_body.settings_table import FRONT
from tests.settings_page_js import page_js


def test_home_shows_robot_status_and_links_the_host_pages():
    assert "api('/api/reachy-mini/settings')" in home.JS
    assert "rb.name||'Reachy Mini'" in home.JS
    assert "on?T('Connected'):T('Not connected')" in home.JS
    assert "...grpsFor('home',c)" in home.JS and "needs(['ai'])" in home.JS
    assert shell_style.nav()[0][0] == "home"


def test_the_registry_rows_that_open_the_ai_voice_and_status_pages_are_search_targets_only():
    assert FRONT["home"]["rows"] == []  # the sidebar is the one way between pages
    js = page_js()
    assert "SET.push({id:'ai',page:'ai'" in js and "()=>nav('ai','')" in js and "api('/api/reachy-mini/brain')" in js  # the AI row reads the brain the AI page reads
    assert "nav('voice','')" in voice.JS
    assert "location.href='/health'" in system.JS
