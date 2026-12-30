"""PERCEPT-42: awake and idle, the robot looks about the room slowly, goes back to where it was, and never does it with a face held.

These run the real body helper loop (home_body.main) with a recording movement manager, as test_home_cue_wiring does."""
import json
import random
import sys
import time

import pytest

from maipai_bot_host.presence import idle_gaze as gaze  # the policy is shared; its constants live there
import home_body
import home_gestures
from test_home_cue_wiring import start, wait_for
from test_turn_to import run_main


def quick(monkeypatch):
    """Short gaps, holds and turns so a few looks fit in seconds. The slow real values are checked on their own below."""
    monkeypatch.setattr(gaze, "GAP_S", (0.2, 0.5))
    monkeypatch.setattr(gaze, "HOLD_S", (0.1, 0.2))
    monkeypatch.setattr(home_gestures, "CUE_GAP_S", 0.1)
    monkeypatch.setattr(home_gestures, "ABOUT_MIN_S", 0.2)
    monkeypatch.setattr(home_gestures, "ABOUT_DEG_PER_S", 400.0)
    monkeypatch.setattr(home_body, "MOVE_SETTLE_S", 0.1)


def start_with_a_face(monkeypatch):
    """Like start(), but a face is in view, so the loop's own face lock may move the head a little at once."""
    holder = {}
    run_main(monkeypatch, [json.dumps({"command": "listening"})], holder)
    assert holder["manager"] is not None
    return holder["manager"], sys.stdin


def yaws(manager):
    """The yaw of each finite move the manager was given, in order (the hold that never ends is left out)."""
    return [move.target_head_pose[5] for move in manager.moves if move.duration != float("inf")]


def test_idle_and_awake_it_looks_to_one_side_and_comes_back(monkeypatch):
    quick(monkeypatch)
    manager, _stdin = start(monkeypatch)
    def looked_two_ways_and_came_back():
        seen = yaws(manager)
        first = next((i for i, y in enumerate(seen) if abs(y) >= 15.0), None)
        return (first is not None and len({round(y) for y in seen if abs(y) >= 15.0}) >= 2
                and any(abs(y) < 1.0 for y in seen[first + 1:]))

    assert wait_for(looked_two_ways_and_came_back, 60.0), yaws(manager)    # the places are random and the machine may be busy
    seen = yaws(manager)
    out = [y for y in seen if abs(y) >= 15.0]
    assert all(gaze.OFFSET_DEG[0] - 1 <= abs(y) <= gaze.YAW_LIMIT_DEG + 1 for y in out)
    assert len({round(y) for y in out}) >= 2                       # not the same place every time
    first = next(i for i, y in enumerate(seen) if abs(y) >= 15.0)
    assert any(abs(y) < 1.0 for y in seen[first + 1:])             # and it went back to where it was resting


def test_with_a_face_held_it_never_looks_about(monkeypatch):
    quick(monkeypatch)
    tick = [0]

    def face(opener=None):
        tick[0] += 1                                               # a face that moves a hair, so it is live and not a repeated answer
        return (0.0, 0.001 * (tick[0] % 5))

    monkeypatch.setattr(home_body, "face_target", face)
    manager, _stdin = start_with_a_face(monkeypatch)
    time.sleep(3.0)                                                # many chances: a look would start every half second
    assert all(abs(y) < 15.0 for y in yaws(manager))


def test_while_it_speaks_it_does_not_look_about(monkeypatch):
    quick(monkeypatch)
    manager, stdin = start(monkeypatch)
    stdin.lines.append(json.dumps({"command": "speak"}))
    assert wait_for(lambda: manager.speaking is True, 5.0)
    before = len(yaws(manager))                                    # a busy machine may let a look start before the command is read
    time.sleep(2.0)
    assert all(abs(y) < 15.0 for y in yaws(manager)[before:])


def test_the_real_pace_is_slow_and_uneven():
    assert gaze.GAP_S[0] >= 6.0 and gaze.GAP_S[1] > gaze.GAP_S[0] + 5.0
    assert home_gestures.ABOUT_DEG_PER_S <= 30.0 and home_gestures.ABOUT_MIN_S >= 1.0
    cues = home_gestures.CueRunner()
    assert cues.start("about", 40.0, (0.0, 0.0), 100.0) is None
    (_at, outward), (back_at, back) = cues.steps
    assert outward[0] == "head" and outward[4] >= 1.2 * 1.0         # at 22 degrees a second, 40 degrees takes under two seconds, never a snap
    assert back[0] == "turn" and back[1] == 0.0 and back_at > 100.0 + outward[4]


def test_a_look_goes_back_to_where_it_was_resting_not_to_straight_ahead():
    cues = home_gestures.CueRunner()
    assert cues.start("about", -35.0, (20.0, -4.0), 10.0) is None
    assert cues.steps[1][1][1:3] == (20.0, -4.0)


def test_looks_are_spread_over_both_sides_and_some_go_back_to_where_a_face_was():
    rng = random.Random(7)
    g = gaze.Gaze(rng, now=0.0)
    g.note_face(-35.0, 0.0)
    plans = []
    for step in range(400):
        g.note_face(-35.0, 95.0 * step + 94.0)         # someone keeps being seen there
        plan = g.due(95.0 * step + 95.0, 0.0)
        if plan:
            plans.append(plan)
    sides = [1 if yaw > 0 else -1 for _kind, yaw, _hold in plans]
    faces = [p for p in plans if p[0] == "face"]
    assert len(plans) >= 300 and 0.15 < len(faces) / len(plans) < 0.65
    assert all(abs(p[1] - (-35.0)) <= 3.01 for p in faces)
    assert sides.count(1) > 40 and sides.count(-1) > 40
    assert len({round(g.rng.uniform(*gaze.GAP_S)) for _ in range(50)}) > 3
