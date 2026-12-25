"""One motion gate: speed, acceleration, interval between motor changes, and no move while held."""
import pathlib
import sys
import time

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import math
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


def test_a_wake_enable_refused_by_the_gap_is_sent_again_when_the_gap_has_passed():
    """Lifted 3 s after the motors came on, woken at 7 s: the enable is refused, then sent at 10.5 s, never inside the gap (2026-12-25)."""
    gate, clock, sent, _ = make()
    later = []
    gate.call("/api/motors/set_mode/enabled")
    clock.t += 3
    gate.call("/api/motors/set_mode/disabled")
    clock.t += 4
    now = motion_gate.enable_when_allowed(lambda: gate.call("/api/motors/set_mode/enabled"), lambda s, call: later.append((s, call)))
    assert now is False and len(later) == 1 and later[0][0] > 3.0              # refused now, asked again after the rest of the gap
    clock.t += later[0][0]
    later[0][1]()
    enables = [p for p, _ in sent if p.endswith("enabled")]
    assert len(enables) == 2


def test_a_refused_wake_enable_gives_up_after_its_tries_and_never_floods():
    clock = motion_gate.time
    calls, later = [], []

    def refuse():
        calls.append(1)
        raise motion_gate.MoveRefused("enable was sent 1 s ago")
    motion_gate.enable_when_allowed(refuse, lambda s, call: later.append(call))
    while later:
        later.pop(0)()
    assert len(calls) == 3                                                    # now, and two more


def test_other_paths_pass_through_untouched():
    gate, clock, sent, _ = make(blocked=True)
    gate.call("/api/volume/set", {"volume": 5})
    assert sent == [("/api/volume/set", {"volume": 5})]


def test_a_goto_of_the_antennas_and_body_is_stretched_too():
    sent = []
    gate = motion_gate.Gate(lambda path, body, timeout: sent.append(body))
    gate.call(motion_gate.GOTO, {"antennas": [math.radians(175), math.radians(-175)], "duration": 0.3})
    gate.call(motion_gate.GOTO, {"body_yaw": math.radians(90), "duration": 0.3})
    assert sent[0]["duration"] >= 175 / motion_gate.CEILING_DEG_PER_S and sent[1]["duration"] >= 90 / motion_gate.CEILING_DEG_PER_S


def test_nothing_moves_on_a_robot_without_the_governor():
    gate = motion_gate.Gate(lambda *a: None, governed=lambda: False)
    for path in (motion_gate.GOTO, motion_gate.WAKE_UP, motion_gate.SLEEP, motion_gate.ENABLE):
        with pytest.raises(motion_gate.MoveRefused, match="governor"):
            gate.call(path, {})
    gate.call(motion_gate.DISABLE)


def test_the_governor_is_looked_for_in_pollens_backend(tmp_path):
    backend = tmp_path / "backend.py"
    assert motion_gate.governed(str(backend))          # not a robot: no daemon file, nothing to check
    backend.write_text("class RobotBackend: pass\n")
    assert not motion_gate.governed(str(backend))
    backend.write_text("# maipai-agent motion governor\n")
    beat = tmp_path / "beat.json"
    assert not motion_gate.governed(str(backend), str(beat))      # marked but not running: no beat, fail closed
    beat.write_text('{"at": %f}' % time.time())
    assert motion_gate.governed(str(backend), str(beat))


def test_the_held_refusal_comes_from_the_shared_motion_policy():
    """Golden: Reachy supplies only Facts.held = blocked() (held, lying down or being felt); every other fact stays off."""
    assert motion_gate._motion_policy.__name__ == "maipai_bot_host.motion_policy"
    for blocked in (False, True):
        gate, clock, sent, _ = make(blocked=blocked)
        for path in ("/api/move/goto", "/api/move/play/wake_up", "/api/move/play/goto_sleep", "/api/motors/set_mode/enabled"):
            clock.t += 10
            if blocked:
                with pytest.raises(motion_gate.MoveRefused) as err:
                    gate.call(path, {})
                assert str(err.value) == f"{path} refused: the robot is held or lying down. It moves again when it is set down."
            else:
                gate.call(path, {})
        assert bool(sent) is (not blocked)


def test_motors_off_bypasses_the_policy_while_held():
    gate, clock, sent, _ = make(blocked=True)
    gate.call("/api/motors/set_mode/disabled")
    assert [p for p, _ in sent] == ["/api/motors/set_mode/disabled"]
