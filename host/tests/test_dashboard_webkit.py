"""The dashboard is an app shell: the page never scrolls, the nav stays put, only the main pane scrolls.

Two layers. The CSS rule tests always run. The WebKit proof (Playwright's WebKit is the Safari engine) runs when a Python with Playwright and its WebKit
build exists: `.runs/webkit-venv` (made with: uv venv .runs/webkit-venv; uv pip install --python .runs/webkit-venv/bin/python playwright;
.runs/webkit-venv/bin/python -m playwright install webkit) or the path in MAIPAI_WEBKIT_PYTHON. Without it that one test skips and says how to get it."""

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest
from maipai_bot_host import shell_style

ROOT = Path(__file__).resolve().parents[2]
CSS = Path(shell_style.__file__).read_text(encoding="utf-8")


def rule(selector: str) -> str:
    found = re.search(r"(?m)^" + re.escape(selector) + r"\{([^}]*)\}", CSS)
    assert found, f"no rule for {selector}"
    return found.group(1)


def test_the_body_is_one_window_tall_and_never_scrolls():
    body = rule("body.a2")
    assert "overflow:hidden" in body and "height:100vh" in body and "height:100dvh" in body


def test_the_shell_is_a_grid_with_a_fixed_nav_column_and_the_main_pane():
    app = rule(".a2 .app")
    assert "display:grid" in app and "grid-template-columns:232px minmax(0,1fr)" in app
    assert "height:100vh" in app and "height:100dvh" in app and "overflow:hidden" in app


def test_the_nav_scrolls_alone_and_the_main_pane_is_the_only_scroll_container():
    side = rule(".side")
    assert "overflow-y:auto" in side and "overscroll-behavior:contain" in side and "height:100%" in side and "min-height:0" in side
    pane = rule(".a2 .pane")
    assert "overflow-y:auto" in pane and "-webkit-overflow-scrolling:touch" in pane and "overscroll-behavior:contain" in pane and "height:100%" in pane and "min-height:0" in pane


def test_the_phone_keeps_the_bottom_bar_fixed_and_scrolls_the_pane_above_it():
    phone = CSS[CSS.index("@media (max-width:760px){"):]
    assert ".a2 .app{display:block;" in phone or ".a2 .app{display:block}" in phone
    assert "height:100dvh" in phone or "height:100%" in phone
    assert "position:fixed" in rule(".bottom")


def test_the_main_pane_takes_the_keyboard_without_a_click():
    from maipai_bot_host.settings_ui import render_page

    shell = render_page("en").decode("utf-8")  # the shell is the shared settings engine (maipai_bot_host.settings_ui.shell), drawn from this robot's table
    assert "tabindex:-1" in shell and ".focus({preventScroll:true})" in shell.replace(" ", "")
    assert "window.scrollTo" not in shell, "the page no longer scrolls: scroll the main pane instead"


def _webkit_python() -> Path | None:
    for candidate in (os.environ.get("MAIPAI_WEBKIT_PYTHON"), str(ROOT / ".runs" / "webkit-venv" / "bin" / "python")):
        if candidate and Path(candidate).is_file():
            return Path(candidate)
    return None


WEBKIT_CHECK = r'''
import json
import sys

from playwright.sync_api import sync_playwright

url = sys.argv[1]

with sync_playwright() as pw:
    browser = pw.webkit.launch()
    page = browser.new_page(viewport={"width": 1200, "height": 900})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url + "/settings/home")
    page.wait_for_selector("#view > *")

    def report(name, value):
        ok = value is True
        print(json.dumps({"name": name, "ok": ok, "detail": "" if ok else str(value)}))

    report("the_body_is_one_window_tall", page.evaluate(
        "() => {const s=getComputedStyle(document.body), over=document.documentElement.scrollHeight-window.innerHeight;"
        "return (document.body.classList.contains('a2')&&s.overflow==='hidden'&&over<=1)||'the page scrolls by '+over+'px with overflow '+s.overflow}"))

    report("the_nav_column_is_fixed_beside_the_pane", page.evaluate(
        "() => {const s=getComputedStyle(document.querySelector('.app')), cols=s.gridTemplateColumns.split(' ');"
        "return (s.display==='grid'&&cols.length===2&&Math.round(parseFloat(cols[0]))===232)||'the shell is '+s.display+' with columns '+s.gridTemplateColumns}"))

    report("only_the_nav_and_the_pane_scroll", page.evaluate(
        "() => {const bad=[...document.querySelectorAll('*')].filter(e=>e.scrollHeight>e.clientHeight+1&&getComputedStyle(e).overflowY!=='visible');"
        r"const names=bad.map(e=>e.tagName.toLowerCase()+(typeof e.className==='string'&&e.className.trim()?'.'+e.className.trim().split(/\s+/).join('.'):''));"
        "const outside=names.filter(n=>!n.includes('.side')&&!n.includes('.pane'));"
        "return !outside.length||'these boxes scroll outside the pane: '+outside.join(', ')}"))

    report("the_pane_takes_the_keyboard_without_a_click", page.evaluate(
        "() => {const a=document.activeElement;"
        "return (a&&a.id==='main'&&window.scrollY===0)||'focus sits on '+(a?a.tagName.toLowerCase()+(a.id?'#'+a.id:''):'nothing')+' and the window is at '+window.scrollY}"))

    report("no_script_errors", not errors or errors)

    page.set_viewport_size({"width": 390, "height": 800})
    page.reload()
    page.wait_for_selector("#view > *")
    report("the_bottom_bar_stays_fixed_on_a_phone", page.evaluate(
        "() => {const s=getComputedStyle(document.querySelector('.bottom'));return s.position==='fixed'||'the bottom bar is '+s.position}"))

    browser.close()
'''


def _serve_settings() -> Any:
    """The page the running host serves: this robot's backend on the shared settings server, on a real port."""
    from maipai_bot_host.settings_server import SettingsServer

    from maipai_body.settings_page import SettingsBackend

    backend = SettingsBackend(robot=lambda: {"id": "r-1", "name": "Reachy Mini", "body": "Wireless", "connected": True}, host_address="192.0.2.5:8051")
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    return server


def test_webkit_proves_the_shell_does_not_move():
    python = _webkit_python()
    if python is None:
        pytest.skip("no WebKit: make .runs/webkit-venv (see this file's docstring) or set MAIPAI_WEBKIT_PYTHON")
    import time
    import urllib.request

    server = _serve_settings()
    base = f"http://127.0.0.1:{server.port}"
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(f"{base}/settings", timeout=1)
                break
            except OSError:
                time.sleep(0.5)
        done = subprocess.run([str(python), "-c", WEBKIT_CHECK, base], capture_output=True, text=True, cwd=ROOT, timeout=240)
    finally:
        server.stop()
    lines = [json.loads(line) for line in done.stdout.splitlines() if line.startswith("{")]
    assert lines, done.stdout + done.stderr
    failed = [line for line in lines if not line["ok"]]
    assert not failed and done.returncode == 0, json.dumps(failed, indent=1) + done.stderr[-500:]
