"""Eye contact while talking and idle glance gaps, through the real body helper loop. Not yet tried on a robot."""
import json

import home_body
import home_hold
from maipai_bot_host.presence import idle_timing, mutual_gaze
from test_home_cue_wiring import start, wait_for


def yaws(manager):
    return [move.target_head_pose[5] for move in manager.moves if move.duration != float("inf")]


def talk_with_a_face(monkeypatch):
    monkeypatch.setattr(mutual_gaze, "SUSTAIN_S", 0.1)
    monkeypatch.setattr(mutual_gaze, "HOLD_S", (0.2, 0.2))
    monkeypatch.setattr(home_hold.FaceHold, "holding", lambda self, now: True)
    manager, stdin = start(monkeypatch)
    stdin.lines.append(json.dumps({"command": "speak"}))
    return manager


def test_plan_p3_a_held_face_gets_a_glance_aside_and_back_while_talking(monkeypatch):
    monkeypatch.setenv("AGENT_EYE_RHYTHM", "1")
    manager = talk_with_a_face(monkeypatch)
    assert wait_for(lambda: len(yaws(manager)) >= 2, 10.0), yaws(manager)
    out, back = yaws(manager)[:2]
    assert abs(out) > 1.0 and abs(back) < 0.01


def test_plan_p3_the_rhythm_is_off_unless_turned_on(monkeypatch):
    monkeypatch.delenv("AGENT_EYE_RHYTHM", raising=False)
    manager = talk_with_a_face(monkeypatch)
    assert not wait_for(lambda: bool(yaws(manager)), 2.0), yaws(manager)


def test_plan_p22_idle_glances_follow_the_tuned_gaps(monkeypatch):
    monkeypatch.setenv("AGENT_IDLE_TIMING", "1")
    monkeypatch.setattr(idle_timing, "GLANCE_GAP_S", (0.2, 0.2))
    monkeypatch.setattr(idle_timing, "GLANCE_BASE_CHANCE", 1.0)
    monkeypatch.setattr(home_body, "TIME_SCALE", 1.0)
    manager, _stdin = start(monkeypatch)
    assert wait_for(lambda: len(yaws(manager)) >= 2, 10.0), yaws(manager)
