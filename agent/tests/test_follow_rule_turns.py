"""What the follow rule (lead 5 degrees) does to a fast head turn on a motor that is not ideal. Simulated motors on the fake bus, not the robot."""
import math
from collections import deque
from types import SimpleNamespace

import numpy as np
import pytest

from test_governed_daemon import Backend, Clock, Controller, gd, joint_limits, no_handling_flag, pollens_library  # noqa: F401

TICK = 0.02
TURN = 60.0


class SlowBody(Controller):
    """The body motor trails its goal by `lag_s`, needs `need` degrees of error to carry its load, and is read `late_s` after the fact."""

    def __init__(self, clock, lag_s, late_s, need):
        super().__init__()
        self.clock, self.lag_s, self.need = clock, lag_s, need
        self.goal, self.at, self.stepped = 0.0, 0.0, clock.now
        self.reads = deque([0.0] * (round(late_s / TICK) + 1), maxlen=round(late_s / TICK) + 1)
        self.goals = [0.0]

    def set_body_rotation(self, value):
        self.goal = float(value)
        self.goals.append(math.degrees(self.goal))

    def move(self):
        error = math.degrees(self.goal) - self.at
        drive = max(0.0, abs(error) - self.need)
        self.at += math.copysign(min(drive * TICK / self.lag_s, drive), error)
        self.reads.append(self.at)

    def get_last_position(self):
        return SimpleNamespace(body_yaw=math.radians(self.reads[0]), stewart=list(self.stewart), antennas=list(self.antennas))


def turn(monkeypatch, lead, lag_s, late_s, need):
    from dataclasses import replace

    from reachy_mini.kinematics import AnalyticalKinematics
    level = list(AnalyticalKinematics().ik(np.eye(4), body_yaw=0.0))
    if lead is None:                            # the same governor without the follow rule
        monkeypatch.setattr(gd, "ACTUATORS", tuple(replace(a, max_lead=None, hold_max=0.0, hold_rate=0.0) for a in gd.ACTUATORS))
    clock = Clock()

    class Wired(Backend):
        def __init__(self):
            super().__init__()
            self.c = SlowBody(clock, lag_s, late_s, need)

    gd.apply(Wired, clock=clock)
    backend = Wired()
    motor = backend.c._real
    motor.stewart = level[1:]
    backend.want = [0.0, *level[1:]]
    backend._update()
    backend.want[0] = math.radians(TURN)
    arrived = None
    for i in range(400):
        clock.now += TICK
        motor.move()
        backend._update()
        if arrived is None and abs(TURN - motor.at) <= max(2.0, need + 1.0):
            arrived = (i + 1) * TICK
    back = max(a - b for a, b in zip(motor.goals, motor.goals[1:]))     # how far one write ever stepped the command backwards
    return arrived, back


MOTORS = [(0.1, 0.0, 0.0), (0.08, 0.12, 0.0), (0.053, 0.02, 8.0)]       # plain lag; a late read; a loaded joint


def test_a_motor_with_plain_lag_turns_the_same_with_or_without_the_follow_rule(monkeypatch):
    with_rule = turn(monkeypatch, joint_limits.HEAD.lead, *MOTORS[0])
    assert with_rule == turn(monkeypatch, None, *MOTORS[0])


@pytest.mark.xfail(strict=True, reason="open: the 5 degree follow rule saws the command on a late read or a loaded motor (simulated)")
@pytest.mark.parametrize("motor", MOTORS[1:], ids=["late read", "loaded"])
def test_the_follow_rule_does_not_slow_or_jerk_a_fast_turn(monkeypatch, motor):
    arrived, back = turn(monkeypatch, joint_limits.HEAD.lead, *motor)
    free_arrived, _ = turn(monkeypatch, None, *motor)
    assert arrived <= free_arrived * 1.2, (arrived, free_arrived)
    assert back <= 0.5, back


def test_a_late_read_turn_is_not_logged_as_held(monkeypatch, caplog):
    caplog.set_level("INFO")
    turn(monkeypatch, joint_limits.HEAD.lead, *MOTORS[1])
    assert "held or pushed" not in caplog.text


def test_a_body_motor_that_does_not_move_is_still_logged(monkeypatch, caplog):
    caplog.set_level("INFO")
    turn(monkeypatch, joint_limits.HEAD.lead, 1e9, 0.0, 0.0)            # a motor that never arrives: held or jammed
    assert "body_yaw is held or pushed" in caplog.text or "body_yaw is not responding" in caplog.text
