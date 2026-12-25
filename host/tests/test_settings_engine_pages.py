# ruff: noqa: E501
"""The four settings pages and the search, drawn by the shared settings engine from this robot's table, in a real Chrome (skipped when this machine has none)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from tests.chrome_cdp import CHROME, ChromePage
from tests.test_mini_updates import _setup

ERRORS = "window.__errs=[];addEventListener('error',e=>window.__errs.push(e.message));addEventListener('unhandledrejection',e=>window.__errs.push(String(e.reason)))"
LABELS = "JSON.stringify([...document.querySelectorAll('#view .r .rl,#view .r .lkl')].map(e=>e.textContent.trim()))"


@pytest.fixture()
def pages(tmp_path, monkeypatch) -> Any:
    if CHROME is None:
        pytest.skip("Chrome is not installed")
    from maipai_bot_host.settings_server import SettingsServer

    from maipai_body.settings_page import SettingsBackend

    setup, _by_url = _setup(tmp_path / "s", monkeypatch)
    backend = SettingsBackend(robot=lambda: {"id": "r-1", "name": "Reachy Mini", "body": "Wireless", "connected": True}, host_address="192.0.2.5:8051")
    backend.brain_setup = setup
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    page = ChromePage(tmp_path / "chrome", (1200, 900), before=ERRORS)
    try:
        yield page, server
    finally:
        page.close()
        server.stop()


def _open(page: Any, server: Any, fragment: str) -> None:
    page.goto(f"http://127.0.0.1:{server.port}/settings{fragment}")
    page.wait_for("document.querySelector('#view')&&document.querySelector('#view').children.length>0")


def _labels(page: Any) -> list[str]:
    return json.loads(page.eval(LABELS))


def test_home_shows_the_robot_card_and_no_links_to_other_pages(pages) -> None:
    page, server = pages
    _open(page, server, "#home")
    page.wait_for("document.querySelector('.hero')")
    assert page.text(".hero .hn") == "Reachy Mini"
    assert _labels(page) == []  # the sidebar is the one way to another page
    assert page.eval("[...document.querySelectorAll('[data-nav]')].filter(a=>a.closest('.side')).map(a=>a.dataset.nav).join()") == "home,control,robot,ai,voice,health,network,system"
    assert page.eval("!!document.querySelector('.side .find input')"), "the search box sits in the sidebar once the script has run"
    assert page.eval("window.__errs") == []


def test_voice_and_system_pages_describe_the_robot_not_the_local_host(pages) -> None:
    page, server = pages
    _open(page, server, "#voice")
    # this test server has no robot kit (/api/home), so the page says where to look instead of showing the Local host's voice list and wake word package
    page.wait_for("document.querySelector('#view .empty2')")
    assert not page.eval("!!document.querySelector('#view [data-needs=wakepkg]')") and not page.eval("!!document.querySelector('#view .vpg')")
    _open(page, server, "#system")
    page.wait_for("document.querySelectorAll('#view .r').length>=3")
    labels = _labels(page)
    assert labels[:2] == ["Host version", "Host address"] and "Status" not in labels and "Open this page on your phone" in labels
    assert "Keep the host running" not in labels
    assert page.eval("window.__errs") == []


def test_ai_page_is_the_kits_card_without_the_mini_ai_panel(pages) -> None:
    page, server = pages
    _open(page, server, "#home")
    page.wait_for("document.querySelector('.hero')")
    # this server has Mini AI installed, so answer /api/home as a robot running the agent's dashboard does: the kit card must win
    kit = json.dumps({"brain": {"mode": "spark", "label": "MaiPai", "card": {"ai": "the agent answers on the robot."}}})
    page.eval(f"(()=>{{const f=window.fetch;window.fetch=(u,o)=>String(u).includes('/api/home')?Promise.resolve(new Response({json.dumps(kit)},{{headers:{{'Content-Type':'application/json'}}}})):f(u,o);nav('ai','')}})()")
    page.wait_for("document.querySelector('#view').innerText.includes('the agent answers on the robot.')")
    assert page.eval("document.querySelectorAll('.aipp').length") == 0 and not page.eval("!!document.querySelector('.aip')")
    assert page.eval("window.__errs") == []


def test_search_finds_a_row_and_opens_its_page(pages) -> None:
    page, server = pages
    _open(page, server, "#home")
    page.wait_for("document.querySelector('#q')")
    page.eval("(()=>{const q=document.querySelector('#q');q.value='phone';q.dispatchEvent(new Event('input'))})()")
    page.wait_for("!document.querySelector('#hits').hidden&&document.querySelector('#hits .r.go')")
    assert "Open this page on your phone" in page.text("#hits")
    assert page.text("#hits .rpath") == "System"
    page.click("#hits .r.go")
    page.wait_for("location.pathname==='/settings/system/phone'")
    page.wait_for("document.querySelector('#view h1.lt')")
    assert page.eval("window.__errs") == []


def test_an_old_or_unknown_address_lands_on_home_and_a_detail_that_is_not_there_on_its_page(pages) -> None:
    page, server = pages
    _open(page, server, "#missing/old")
    page.wait_for("location.pathname==='/settings/home'")
    _open(page, server, "#voice/nothing")
    page.wait_for("location.pathname==='/settings/voice'")


def test_the_detail_pages_of_this_robot_draw_without_errors(pages) -> None:
    page, server = pages
    _open(page, server, "#voice/wakeword")
    page.wait_for("document.querySelector('#view .lk')")  # the wake word package is off: the lock row
    _open(page, server, "#system/phone")
    page.wait_for("document.querySelector('#view .sub')")
    _open(page, server, "#ai/web-search")
    page.wait_for("document.querySelector('#view .dt .back')")
    assert page.text("#view .dt .back").strip() == "AI"
    assert page.eval("window.__errs") == []
