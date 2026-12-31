"""While Home thinks, the robot looks a little aside and comes back, through the real body helper loop."""
import json

import pytest

import home_body
from test_home_cue_wiring import start, wait_for


def yaws(manager):
    return [move.target_head_pose[5] for move in manager.moves if move.duration != float("inf")]


def test_thinking_looks_aside_then_returns(monkeypatch):
    monkeypatch.setattr(home_body, "THINK_AWAY_AFTER_S", 0.1)
    manager, stdin = start(monkeypatch)
    stdin.lines.append(json.dumps({"command": "thinking"}))
    assert wait_for(lambda: len(yaws(manager)) >= 2, 10.0), yaws(manager)
    out, back = yaws(manager)[:2]
    assert abs(out) == pytest.approx(home_body.THINK_AWAY_DEG)
    assert back == pytest.approx(0.0)


def test_an_answer_before_the_glance_drops_it(monkeypatch):
    monkeypatch.setattr(home_body, "THINK_AWAY_AFTER_S", 1.0)
    manager, stdin = start(monkeypatch)
    stdin.lines.append(json.dumps({"command": "thinking"}))
    stdin.lines.append(json.dumps({"command": "speak"}))
    assert not wait_for(lambda: bool(yaws(manager)), 2.5), yaws(manager)
