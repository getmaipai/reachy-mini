"""Every mover checks the governor beat, and the motors go off when lying down fails."""
import pytest

import agent_service
import home_body
import motion_gate
from test_home_outage import rig, wake_and_fail


class Robot:
    def __init__(self):
        self.sent, self.moves = [], []

    def set_target(self, head=None, antennas=None, body_yaw=None):
        self.sent.append(head)

    def goto_target(self, **kw):
        self.moves.append(kw)


def test_the_conversation_mover_stops_within_a_second_of_the_governor_going_quiet():
    robot, beating, now = Robot(), [True], [0.0]
    home_body.cap_set_target(robot, stopped=lambda: False, governed=lambda: beating[0], clock=lambda: now[0])
    robot.set_target(head="a")
    beating[0], now[0] = False, 1.5
    robot.set_target(head="b")
    assert robot.sent == ["a", "a"]            # the last target sent, nothing new


def test_the_conversation_mover_sends_nothing_at_all_without_the_governor():
    robot = Robot()
    home_body.cap_set_target(robot, stopped=lambda: False, governed=lambda: False, clock=lambda: 0.0)
    robot.set_target(head="b")
    assert robot.sent == []


def test_the_look_around_mover_is_refused_without_the_governor():
    robot = Robot()
    with pytest.raises(motion_gate.MoveRefused):
        motion_gate.goto_from_here(robot, lambda **kw: None, 10.0, 0.0, governed=lambda: False)
    assert robot.moves == []


def test_motors_are_disabled_when_lying_down_fails(monkeypatch):
    service, _ = rig(monkeypatch)
    wake_and_fail(service)
    posted = []

    def post(path, body=None, timeout=30):
        posted.append(path)
        if path == motion_gate.SLEEP:
            raise OSError("daemon busy")

    monkeypatch.setattr(agent_service, "post", post)
    monkeypatch.setattr(agent_service.time, "sleep", lambda s: None)
    service._sleep_home("test")
    assert motion_gate.DISABLE in posted
