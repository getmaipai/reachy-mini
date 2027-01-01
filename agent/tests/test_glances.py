"""After being set down the robot glances around like a person, not a camera sweep (owner, 2026-12-16)."""
import math
import random

import motion_gate
import survey
from test_sweep_moves import FakeRobot, make_pose


def test_glances_are_uneven_in_range_and_never_a_full_pass():
    plans = [survey.glance_plan(random.Random(seed)) for seed in range(200)]
    for plan in plans:
        yaws = [yaw for yaw, _, _ in plan]
        steps = [b - a for a, b in zip(yaws, yaws[1:])]
        assert yaws[0] == 0.0 and 4 <= len(plan) <= 7
        assert all(abs(yaw) <= survey.GLANCE_LIMIT_DEG for yaw in yaws) and max(yaws) - min(yaws) < 250
        assert all(18 <= abs(step) <= 75 for step in steps)
        assert len({round(abs(step)) for step in steps}) > 1          # no fixed step
        assert len({round(pause, 1) for _, _, pause in plan}) > 1 and all(1.6 <= pause <= 4.5 for _, _, pause in plan)
        assert all(-10 <= pitch <= 8 for _, pitch, _ in plan)
    assert sum(1 for plan in plans if [y for y, _, _ in plan] in (sorted(y for y, _, _ in plan), sorted((y for y, _, _ in plan), reverse=True))) < 40
    assert len({tuple(plan) for plan in plans}) == 200


def run(glances, recognized=lambda: False, speaks_after=99):
    moves, finished = [], []
    result = survey.run_survey(lambda y, p: moves.append((y, p)), lambda: b"jpeg", lambda j, y, p: 200,
                               lambda: finished.append(True) or {"verdict": "known"}, lambda: False, glances,
                               sleep=lambda s: None, recognized=recognized, heard=lambda: len(moves) >= speaks_after)
    return result, moves, finished


PLAN = [(0.0, 0.0, 2.0), (40.0, -5.0, 3.0), (-20.0, 2.0, 1.8), (60.0, 0.0, 2.5)]


def test_it_stops_looking_once_home_recognizes_the_room():
    seen = []
    result, moves, finished = run(PLAN, recognized=lambda: seen.append(True) or len(seen) >= 2)
    assert moves == [(0.0, 0.0), (40.0, -5.0)] and finished == [True]
    assert result["stopped"] is None and result["sent"] == 2


def test_talk_in_the_room_does_not_stop_it():
    """A television talks all day: the robot cannot tell it from a person, so talk alone never ends the look-around."""
    result, moves, finished = run(PLAN, speaks_after=2)
    assert result["stopped"] is None and result["sent"] == len(PLAN) and finished == [True]


def test_the_body_stays_for_a_small_turn_and_follows_a_big_one():
    robot = FakeRobot(yaw=0.0, body=0.0)
    motion_gate.goto_from_here(robot, make_pose, 30.0, 0.0, sleep=lambda s: None, head_alone_deg=35.0)
    motion_gate.goto_from_here(robot, make_pose, 80.0, 0.0, sleep=lambda s: None, head_alone_deg=35.0)
    bodies = [round(math.degrees(body)) for _head, body, _seconds in robot.gotos]
    assert bodies == [0, 80]
