"""Reachy's part of the shared Time page (time_facts.py): the robot sets its own time, so the controls are off and one plain line says why; the Test still works."""

from __future__ import annotations

from maipai_bot_host import capabilities, seams, sntp_probe, time_page
from maipai_body import time_facts


def test_the_page_says_the_robot_sets_its_own_time_and_draws_no_controls() -> None:
    import maipai_body  # noqa: F401  (registers the identity and the seam)

    assert capabilities.supports(time_page.CAPABILITY) and seams.time_save_source is None and seams.time_save_zone is None
    view = time_page.view("")
    assert view["supported"] is False and "sets it by itself" in view["line"] and view["zone"] is None
    assert time_page.save_source({"source": "time.example.com"})[0] == 404


def test_the_test_button_still_measures_this_computer(monkeypatch) -> None:
    monkeypatch.setattr(sntp_probe, "probe", lambda server, **kw: {"ok": True, "offset_ms": 3, "server": server})
    status, reply = time_page.run_test({"source": "time.example.com"})
    assert status == 200 and "3 ms behind time.example.com" in reply["message"]
    assert time_facts.read("")["supported"] is False
