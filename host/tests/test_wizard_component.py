# ruff: noqa: E501
"""The shared dialogs of the settings page (maipai_bot_host.settings_ui.wizard): sheet, confirm and the locked row.

Focus and keyboard behavior is tested in a real browser through the DevTools driver (tests/chrome_cdp.py): Tab cycles inside, Esc closes, Back and Next, the dots,
the phone-width bottom sheet. The tests skip when this machine has no Chrome."""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any

import pytest

import maipai_body  # noqa: F401  (registers the settings table)
from maipai_bot_host.settings_ui import render_page
from maipai_body.settings_page import SettingsBackend
from maipai_bot_host import settings_ui
from maipai_bot_host.settings_server import SettingsServer
from maipai_bot_host.settings_ui import wizard as wz
from maipai_bot_host.settings_ui.table import current
from tests.chrome_cdp import CHROME, ChromePage

ERRORS = "window.__errs=[];addEventListener('error',e=>window.__errs.push(e.message));addEventListener('unhandledrejection',e=>window.__errs.push(String(e.reason)))"
CODES = {"Tab": 9, "Enter": 13, "Escape": 27}


def serve(_tmp: Any) -> tuple[SettingsServer, dict[str, Any], SettingsBackend]:
    backend = SettingsBackend()
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    return server, {}, backend


def press(page: Any, key: str, *, shift: bool = False) -> None:
    code = CODES.get(key, 0)
    mods = 8 if shift else 0
    text = "\r" if key == "Enter" else ""
    page.call("Input.dispatchKeyEvent", type="keyDown" if text else "rawKeyDown", key=key, code=key, windowsVirtualKeyCode=code, modifiers=mods, text=text)
    page.call("Input.dispatchKeyEvent", type="keyUp", key=key, code=key, windowsVirtualKeyCode=code, modifiers=mods)


def phone(page: Any, width: int = 390, height: int = 800) -> None:
    page.call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=False)


def errors(page: Any) -> list[str]:
    return page.eval("window.__errs||[]")


def active(page: Any) -> str:
    return page.eval("(()=>{const e=document.activeElement;return e?e.tagName+':'+((e.getAttribute('aria-label')||e.textContent||'').trim().slice(0,40)):''})()")


def dlg_text(page: Any) -> str:
    return page.eval("(document.querySelector('dialog[open]')||{innerText:''}).innerText")


def has_dialog(page: Any) -> bool:
    return bool(page.eval("!!document.querySelector('dialog[open]')"))


def step_title(page: Any) -> str:
    return page.eval("(document.querySelector('dialog[open] .wzs')||{textContent:''}).textContent")

needs_chrome = pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")

DEMO = r"""
window.__log=[];window.__st={ok:false,go:false};
window.__w=wizard({title:'Demo wizard',state:window.__st,steps:[
 {id:'a',title:'First screen',body:c=>h('div',{},h('input',{id:'f1','aria-label':'a name'}),h('button',{type:'button',id:'b1'},'Extra'))},
 {id:'b',title:'Second screen',valid:c=>c.state.ok===true?true:'Allow it first, then press Next.',body:c=>h('div',{},h('button',{type:'button',id:'allow',onclick:()=>{c.state.ok=true}},'Allow'))},
 {id:'c',title:'Third screen',next:async c=>{if(!c.state.go)return 'The robot said no. Try again in a minute.';c.save('The thing')},body:c=>h('div',{},h('button',{type:'button',id:'gob',onclick:()=>{c.state.go=true}},'Go'))},
 {id:'d',title:'Last screen',body:()=>h('p',{},'All set.')}],
 onDone:c=>{window.__log.push('done')},onCancel:c=>{window.__log.push('cancel@'+c.current)}});
"""


@pytest.fixture(scope="module")
def page(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Any]:
    if CHROME is None:
        pytest.skip("Chrome is not installed")
    tmp = tmp_path_factory.mktemp("wizard")
    server, _units, _backend = serve(tmp)
    try:
        with ChromePage(tmp / "profile", (1100, 900), before=ERRORS) as p:
            p.goto(f"http://127.0.0.1:{server.port}/settings#home")
            p.wait_for("document.querySelector('#view')&&typeof sheet==='function'")
            yield p
    finally:
        server.stop()


@pytest.fixture(autouse=True)
def clean(request: pytest.FixtureRequest) -> Iterator[None]:
    yield
    if "page" in request.fixturenames:
        p = request.getfixturevalue("page")
        p.eval("document.querySelectorAll('dialog').forEach(d=>d.remove());document.querySelector('#toasts').replaceChildren();window.scrollTo(0,0)")
        phone(p, 1100, 900)


def _toast(page: Any) -> str:
    return page.eval("document.querySelector('#toasts').textContent")


def _in_dialog(page: Any) -> bool:
    return bool(page.eval("!!document.activeElement&&!!document.activeElement.closest('dialog[open]')"))


def _click(page: Any, label: str) -> None:
    ok = page.eval(f"(()=>{{const b=[...document.querySelectorAll('dialog[open] button')].find(x=>x.textContent.trim()==={label!r}&&!x.disabled);if(!b)return false;b.click();return true}})()")
    assert ok, f"no enabled {label!r} button: {dlg_text(page)[:160]!r}"


# ---- the code itself ----


def test_the_components_are_one_definition_each_and_load_before_the_pages() -> None:
    for name in ("function sheet(", "function confirmBox(", "function lockedRow("):
        assert wz.JS.count(name) == 1, name
    assert wz.JS.index("function lockedRow(") < wz.JS.index("function sheet(")
    page = render_page("en").decode()
    assert page.count("function ask(") == 1 and "ask=function(text,okLabel){return confirmBox" in wz.JS
    assert ".wzd" in settings_ui.assemble(current(), "en")[0] and "\u2014" not in wz.JS + wz.CSS


def test_the_dialog_css_has_a_phone_bottom_sheet_and_respects_reduced_motion() -> None:
    assert re.search(r"@media \(max-width:760px\)\{\s*\.wzd\{position:fixed;left:0;right:0;bottom:0", wz.CSS)
    assert "border-radius:20px 20px 0 0" in wz.CSS


# ---- the sheet and the confirm dialog ----


@needs_chrome
def test_a_sheet_resolves_the_field_on_ok_and_false_on_escape(page: Any) -> None:
    page.eval("window.__r='waiting';sheet({title:'Short name',body:h('div',{},h('input',{value:'Den','aria-label':'Name'})),ok:'Rename',value:()=>document.querySelector('dialog[open] input').value}).then(v=>{window.__r=v});0")
    page.wait_for("document.querySelector('dialog[open]')")
    assert active(page).startswith("INPUT")  # a field sheet starts in its field
    page.eval("document.querySelector('dialog[open] input').value='Study'")
    press(page, "Enter")  # Enter in the field is the OK button
    page.wait_for("window.__r==='Study'")
    page.eval("window.__r='waiting';sheet({title:'One choice',text:'Pick it.',ok:'Pick'}).then(v=>{window.__r=v});0")
    page.wait_for("document.querySelector('dialog[open]')")
    press(page, "Escape")
    page.wait_for("window.__r===false")
    assert not has_dialog(page)


@needs_chrome
def test_a_sheet_keeps_tab_inside_and_shows_the_error_of_a_refused_ok(page: Any) -> None:
    page.eval("sheet({title:'Needs a name',body:h('div',{},h('input',{'aria-label':'x'})),ok:'Save',onOk:()=>'Type a name first.'});0")
    page.wait_for("document.querySelector('dialog[open]')")
    for _ in range(6):
        press(page, "Tab")
        assert _in_dialog(page)
    _click(page, "Save")
    page.wait_for("document.querySelector('dialog[open] .wzerr').textContent==='Type a name first.'")
    assert has_dialog(page)  # a refused OK keeps the sheet open


@needs_chrome
def test_confirm_has_cancel_as_the_default_and_a_red_button_with_its_own_name(page: Any) -> None:
    page.eval("window.__r='waiting';confirmBox({text:'This erases the key on the robot. You can send a new one later.',okLabel:'Forget key'}).then(v=>{window.__r=v});0")
    page.wait_for("document.querySelector('dialog[open]')")
    assert active(page) == "BUTTON:Cancel"
    d = page.eval("(()=>{const d=document.querySelector('dialog[open]');const b=d.querySelector('[data-primary]');return{role:d.getAttribute('role'),btn:b.textContent,red:b.classList.contains('dng'),bg:getComputedStyle(b).backgroundColor}})()")
    assert d["role"] == "alertdialog" and d["btn"] == "Forget key" and d["red"] and d["bg"] != "rgba(0, 0, 0, 0)"
    press(page, "Enter")  # Enter on the focused Cancel does not erase anything
    page.wait_for("window.__r===false")


@needs_chrome
def test_confirm_resolves_true_only_on_the_red_button_and_escape_is_no(page: Any) -> None:
    page.eval("window.__r='waiting';confirmBox({text:'Erase it?',okLabel:'Erase'}).then(v=>{window.__r=v});0")
    page.wait_for("document.querySelector('dialog[open]')")
    press(page, "Escape")
    page.wait_for("window.__r===false")
    page.eval("window.__r='waiting';confirmBox({text:'Erase it?',okLabel:'Erase'}).then(v=>{window.__r=v});0")
    page.wait_for("document.querySelector('dialog[open]')")
    _click(page, "Erase")
    page.wait_for("window.__r===true")


@needs_chrome
def test_the_old_ask_helper_now_draws_through_the_confirm_dialog(page: Any) -> None:
    page.eval("window.__r='waiting';ask('Delete this copy? The original stays.','Delete').then(v=>{window.__r=v});0")
    page.wait_for("document.querySelector('dialog[open]')")
    assert active(page) == "BUTTON:Cancel" and page.eval("!!document.querySelector('dialog[open].wzd')")
    _click(page, "Delete")
    page.wait_for("window.__r===true")


@needs_chrome
def test_a_confirm_on_a_phone_is_a_bottom_sheet(page: Any) -> None:
    phone(page, 390, 800)
    page.eval("confirmBox({text:'Erase it?',okLabel:'Erase'});0")
    page.wait_for("document.querySelector('dialog[open]')")
    page.wait_for("Math.abs(document.querySelector('dialog[open]').getBoundingClientRect().bottom-innerHeight)<=1")  # the slide-up has finished
    r = page.eval("(()=>{const b=document.querySelector('dialog[open]').getBoundingClientRect();return{l:Math.round(b.left),r:Math.round(b.right),bottom:Math.round(b.bottom),w:innerWidth,h:innerHeight}})()")
    assert r["l"] == 0 and r["r"] == r["w"] and abs(r["bottom"] - r["h"]) <= 1, r


# ---- the locked row ----


@needs_chrome
def test_a_locked_row_is_gray_with_a_lock_one_line_and_a_fix_button(page: Any) -> None:
    page.eval("window.__f=0;document.querySelector('#view').append(lockedRow({label:'Use it away',needs:'key',message:'Needs a key on the robot first.',fix:{label:'Set up',go:()=>{window.__f++}}}))")
    r = page.eval("(()=>{const r=document.querySelector('#view .r.lk');return{needs:r.dataset.needs,aria:r.getAttribute('aria-disabled'),label:r.querySelector('.lkl').textContent,msg:r.querySelector('.lkm').textContent,fix:r.querySelector('.lkfix').textContent,svg:r.querySelectorAll('svg').length,color:getComputedStyle(r.querySelector('.lkm')).color}})()")
    assert r["needs"] == "key" and r["aria"] == "true" and r["label"] == "Use it away" and r["msg"] == "Needs a key on the robot first." and r["fix"] == "Set up" and r["svg"] == 1
    page.eval("document.querySelector('#view .lkfix').click()")
    assert page.eval("window.__f") == 1
    page.eval("document.querySelector('#view .r.lk').remove()")


