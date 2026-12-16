"""One motion gate: speed, acceleration, interval between motor changes, and no move while held."""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import motion_gate  # noqa: E402


class Clock:
    t = 100.0

    def __call__(self):
        return self.t


def make(blocked=False):
    clock, sent = Clock(), []
    state = {"blocked": blocked}
    gate = motion_gate.Gate(lambda path, body, timeout: sent.append((path, body)) or {}, blocked=lambda: state["blocked"], clock=clock)
    return gate, clock, sent, state


def test_a_fast_goto_is_stretched_to_the_speed_and_acceleration_limit():
    duration = motion_gate.plan_duration(0.0, 120.0, 0.5)
    assert 120.0 / duration <= motion_gate.MAX_DEG_PER_S
    assert 6 * 120.0 / duration ** 2 <= motion_gate.MAX_ACCEL_DEG_S2 + 1e-9
    assert motion_gate.plan_duration(0.0, 1.0, 10.0) == 10.0       # a slow move is left alone


def test_goto_is_clamped_to_the_head_limits_and_slowed():
    gate, clock, sent, _ = make()
    gate.call("/api/move/goto", {"head_pose": {"yaw": 5.0, "pitch": 3.0}, "duration": 0.1})   # radians: far past the head limits
    body = sent[0][1]
    assert abs(body["head_pose"]["yaw"]) <= motion_gate.math.radians(motion_gate.YAW_LIMIT_DEG) + 1e-9 and body["duration"] > 0.1


def test_every_move_is_refused_while_held_but_motors_off_is_not():
    gate, clock, sent, _ = make(blocked=True)
    for path in ("/api/move/goto", "/api/move/play/wake_up", "/api/move/play/goto_sleep", "/api/motors/set_mode/enabled"):
        with pytest.raises(motion_gate.MoveRefused):
            gate.call(path, {})
    gate.call("/api/motors/set_mode/disabled")
    assert [p for p, _ in sent] == ["/api/motors/set_mode/disabled"]


def test_motors_on_and_wake_up_have_a_minimum_gap():
    gate, clock, sent, _ = make()
    gate.call("/api/motors/set_mode/enabled")
    gate.call("/api/move/play/wake_up")                  # one wake: enable then wake_up together is allowed
    clock.t += 4
    with pytest.raises(motion_gate.MoveRefused):
        gate.call("/api/motors/set_mode/enabled")
    with pytest.raises(motion_gate.MoveRefused):
        gate.call("/api/move/play/wake_up")
    clock.t += motion_gate.MOTOR_GAP_S
    gate.call("/api/motors/set_mode/enabled")


def test_other_paths_pass_through_untouched():
    gate, clock, sent, _ = make(blocked=True)
    gate.call("/api/volume/set", {"volume": 5})
    assert sent == [("/api/volume/set", {"volume": 5})]
