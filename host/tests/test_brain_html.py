# ruff: noqa: E501
"""The brain page is one static file: check its contract with the server routes and that nothing switches without a click."""

import re
from pathlib import Path

PAGE = (Path(__file__).resolve().parent.parent / "maipai_body" / "static" / "brain.html").read_text(encoding="utf-8")


def test_ids_and_routes() -> None:
    for needle in ("brain-cards", "brain-banner", "brain-message", 'fetch("/api/brain")', 'fetch("/api/brain/switch"', "aria-live", "<h1>Choose a brain</h1>"):
        assert needle in PAGE, needle


def test_switch_only_inside_a_click_path() -> None:
    assert PAGE.count("/api/brain/switch") == 1
    interval = re.search(r"setInterval\((.*?)\);", PAGE, re.S)
    assert interval is not None and "choose" not in interval.group(1) and "switch" not in interval.group(1)
    assert 'addEventListener("click"' in PAGE


def test_safe_and_plain() -> None:
    assert "innerHTML" not in PAGE
    assert "\u2014" not in PAGE and "!" not in re.sub(r"<!doctype", "", PAGE, flags=re.I).replace("!==", "").replace("!=", "").replace("!o.", "").replace("!state", "").replace("!busy", "")
    assert "Cloud" not in PAGE
    assert not re.search(r"https?://", PAGE)
