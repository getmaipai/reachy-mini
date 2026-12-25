"""The Reachy dashboard: four sections, registered routes and usable search targets."""
from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

import maipai_body  # noqa: F401  (registers the identity and the settings table)
from maipai_bot_host import shell_style
from maipai_bot_host.dashboard_shell import ACTIVE, apply
from maipai_bot_host import i18n
from maipai_bot_host.settings_ui import shell
from maipai_bot_host.settings_ui.table import current
from tests.settings_page_js import page_js

PAGES = ['home', 'ai', 'voice', 'system']  # the settings sections
NAV_IDS = ['home', 'control', 'robot', 'ai', 'voice', 'health', 'system']  # the sidebar: sections and this robot's own pages
SOURCE = page_js()
DETAILS = set(re.findall(r"DETAIL\['([^']+)'\]\s*=", SOURCE))
TABLE = current()


def test_navigation_has_the_sections_and_the_robot_pages_in_order():
    assert [n[0] for n in shell_style.nav()] == NAV_IDS
    assert [n[1] for n in shell_style.nav()] == ['Home', 'Control', 'Robot', 'AI', 'Voice', 'Health', 'System']
    assert set(re.findall(r'PAGE2\.(\w+)\s*=', SOURCE)) == set(PAGES)
    assert list(TABLE.front) == PAGES
    assert [n[0] for n in shell.nav_items(TABLE)] == NAV_IDS
    paths = {n[0]: n[2] for n in shell_style.nav()}
    assert paths == {'home': '/', 'control': '/control', 'robot': '/robot', 'ai': '/settings/ai', 'voice': '/settings/voice', 'health': '/health', 'system': '/settings/system'}
    for ident, label, path, _ in shell_style.nav():
        if ident in PAGES:  # the shared labels are translated by the host; Control, Robot and Health are this robot's own
            assert i18n.CATALOG['en'][label]


def test_all_detail_routes_belong_to_a_current_section():
    assert {'system/phone', 'voice/wakeword', 'ai/interpreter', 'ai/language-coach', 'ai/web-search'} <= DETAILS
    assert {k.split('/')[0] for k in DETAILS} <= set(PAGES)


def test_search_results_open_registered_pages_or_wrapped_urls():
    dropped = {'brain', 'speech'}  # shared rows that settings_ui_p_ai.py removes at start: the brain wizard row (the ai row replaces it) and a row for a page this robot lacks
    assert all(f"id==='{i}'" in SOURCE or f"'{i}'" in SOURCE for i in dropped)
    entries = [e for e in re.findall(r"SET\.push\(\{id:'(\w+)',page:'(\w+)'(.*)", SOURCE) if e[0] not in dropped]
    ids = {e[0] for e in entries} | set(re.findall(r"SET\.push\(\{id:'(\w+)',page:NETP", SOURCE))  # the shared Network rows sit on this robot's System page (NETP)
    assert len(entries) >= 12
    for _id, page, rest in entries:
        assert page in PAGES
        for target in re.findall(r"nav\('(\w+)','([\w-]*)'\)", rest):
            assert target[0] in PAGES
            if target[1]:
                assert f'{target[0]}/{target[1]}' in DETAILS
        for url in re.findall(r"location\.href='([^']+)'", rest):
            assert url in TABLE.wrapped or url in {n[2] for n in shell_style.nav()}  # a search hit may open a page that is a sidebar item
    for page, spec in TABLE.front.items():  # every row a front page names is a registry row
        assert set(spec['rows']) <= ids, page
    assert "pathOf=e=>" in SOURCE and "'aria-controls':'hits'" in SOURCE


OLD_ROUTES = [  # the addresses people had before the settings engine: all four sections and their detail pages
    ('', 'home', ''), ('#home', 'home', ''), ('#ai', 'ai', ''), ('#voice', 'voice', ''), ('#system', 'system', ''),
    ('#voice/wakeword', 'voice', 'wakeword'), ('#system/phone', 'system', 'phone'),
    ('#ai/interpreter', 'ai', 'interpreter'), ('#ai/language-coach', 'ai', 'language-coach'), ('#ai/web-search', 'ai', 'web-search'),
    ('#missing/old', 'home', ''),
]


@pytest.mark.parametrize('fragment,page,detail', OLD_ROUTES)
def test_hash_routes_resolve_in_the_page_script(fragment, page, detail):
    node = shutil.which('node')
    if node is None:
        pytest.skip('node is not installed')
    raw = fragment[1:] or 'home'
    a, _, b = raw.partition('/')
    assert shell.resolve_route(TABLE, a, b) == {'page': page, 'detail': detail, 'tab': '', 'url': ''}
    loc = re.search(r'function loc\(\)\{[\s\S]*?\n return\{page:r\.page,detail:r\.detail\}\}', SOURCE)[0]
    set_url = re.search(r'function setUrl\([\s\S]*?\n', SOURCE)[0]
    for where in ({'pathname': '/settings', 'hash': fragment, 'search': ''}, {'pathname': '/settings/' + raw, 'hash': '', 'search': ''}):
        code = (f'const SECT="/settings/",NAV2={json.dumps(shell.nav_items(TABLE))},HIDDEN={json.dumps(shell.hidden_pages(TABLE))},ROUTES={json.dumps(dict(TABLE.routes))},HOME={json.dumps(shell.home_id(TABLE))};'
                f'const HOOKS={{tab(){{}}}},history={{replaceState(){{}},pushState(){{}}}};const location={json.dumps(where)};{shell.RESOLVE_JS}{set_url}{loc}\nconsole.log(JSON.stringify(loc()))')
        run = subprocess.run([node, '-e', code], capture_output=True, text=True, check=True)
        assert json.loads(run.stdout) == {'page': page, 'detail': detail}


def test_wrapped_pages_share_the_navigation_and_active_section():
    assert dict(TABLE.wrapped) == {'/brain': 'ai'}  # Health is its own item now, so it is not wrapped under System
    for active, section in {**ACTIVE, 'brain': 'ai', 'health': 'health', 'control': 'control', 'robot': 'robot', 'home': 'home'}.items():
        if active == 'settings':
            continue
        html = apply('<html><head><style></style></head><body><main><h1>x</h1></main></body></html>', active)
        assert len(re.findall(rf'data-nav="{section}" aria-current=(?:"page"|page)', html)) == 2, active
        assert len(re.findall(r'<a [^>]*aria-current', html)) == 2
        for _, label, _, _ in shell_style.nav():
            assert f'>{label}</a>' in html


def test_ai_page_is_the_kit_card_without_a_link_to_the_local_brain_page():
    from maipai_body.settings_ui_p_ai import JS

    assert "link.href='/brain'" not in JS and "kitCard(v,'ai')" in JS


def test_reachy_declares_the_three_dashboard_capabilities():
    from maipai_bot_host import capabilities

    assert all(capabilities.supports(name) for name in ("motion", "camera", "health_panel"))


def test_phone_navigation_fits_and_marks_one_active_section():
    html = shell_style.bottom_html('voice')
    assert html.count('<a ') == 7 and html.count('aria-current=page') == 1
    assert all(len(n[1].split()) == 1 and len(n[1]) <= 11 for n in shell_style.nav())
    assert 7 * 46 + 8 <= 375
    assert 'min-width:46px' in shell_style.CSS and 'justify-content:space-around' in shell_style.CSS
