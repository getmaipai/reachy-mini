"""Sleep and wake through the gate: motor mode before any move, and the sleep pose held for 1 s before the motors go limp."""
from __future__ import annotations

from maipai_body.bodies.reachy_mini import motors
from tests.motor_fakes import FakeMotorBus


class Inner:
    profile = None


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds

    slept: list = []


def gate(bus):
    clock = Clock()
    clock.slept = []
    g = motors.MotorGate(Inner(), bus, clock=clock, sleep=clock.sleep)
    return g, clock


def test_wake_enables_the_motors_before_the_wake_move():
    bus = FakeMotorBus()
    bus.mode = "disabled"
    g, _ = gate(bus)
    g.wake_up()
    assert bus.calls.index("set_motor_mode:enabled") < bus.calls.index("wake_up")


def test_sleep_holds_one_second_then_goes_limp():
    bus = FakeMotorBus()
    bus.mode = "enabled"
    g, clock = gate(bus)
    g.goto_sleep()
    assert bus.calls.index("goto_sleep") < bus.calls.index("set_motor_mode:disabled")
    assert sum(clock.slept) >= motors.SLEEP_HOLD_S == 1.0
    assert bus.mode == "disabled"


def test_a_failed_sleep_move_does_not_cut_the_torque():
    bus = FakeMotorBus()

    def boom():
        raise RuntimeError("daemon refused")

    bus.goto_sleep = boom
    g, _ = gate(bus)
    try:
        g.goto_sleep()
    except RuntimeError:
        pass
    assert bus.mode == "enabled"
