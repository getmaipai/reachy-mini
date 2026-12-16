"""The shared robot core throttles repeated safe stops while a body stays lost."""

from __future__ import annotations

import maipai_bot_host.robot.core as core
import pytest
from maipai_bot_host.hal.errors import BodyLost

from maipai_body.bodies.fake import FakeBody


def _lost_robot():
    body = FakeBody(capabilities=["light_ring", "head_pan_tilt", "lease", "estop"])
    robot = body.robot
    dispatch = robot._dispatch

    def fail_ring(part, verb, *args, **kwargs):
        if part == "leds":
            raise BodyLost("fake link dropped")
        return dispatch(part, verb, *args, **kwargs)

    robot._dispatch = fail_ring
    runs = []
    original = robot._safe_stop

    def counting(**kwargs):
        runs.append(kwargs)
        return original(**kwargs)

    robot._safe_stop = counting
    return body, robot, runs, dispatch


def _write(robot):
    with pytest.raises(BodyLost):
        robot.leds.many([{"index": i, "rgb": [1, 1, 1]} for i in range(12)])


def test_twenty_failing_writes_run_the_safe_stop_once(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(core.time, "monotonic", lambda: now[0])
    _body, robot, runs, _dispatch = _lost_robot()
    for _ in range(20):
        _write(robot)
        now[0] += 0.12
    assert len(runs) == 1
    assert robot.estop_cause == "body_lost"


def test_the_safe_stop_runs_again_after_the_backoff(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(core.time, "monotonic", lambda: now[0])
    _body, robot, runs, _dispatch = _lost_robot()
    _write(robot)
    now[0] += core.SAFE_STOP_BACKOFF_S + 1
    _write(robot)
    assert len(runs) == 2


def test_a_new_loss_after_the_stop_was_released_runs_the_safe_stop_at_once(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(core.time, "monotonic", lambda: now[0])
    _body, robot, runs, dispatch = _lost_robot()
    _write(robot)
    robot._dispatch = dispatch
    robot.estop.release()
    robot._dispatch = lambda part, verb, *a, **kw: (_ for _ in ()).throw(BodyLost("fake link dropped")) if part == "leds" else dispatch(part, verb, *a, **kw)
    now[0] += 1.0
    _write(robot)
    assert len(runs) == 2
