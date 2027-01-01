"""Plan rows that run in the kit behind an off-by-default switch, each driven through the kit's own code.

P4 AGENT_MOTION_ORDER, P30 AGENT_ANTENNA_GESTURES, P80 AGENT_LEARNED_UP, P86 AGENT_STALL_RELEASE.
Offline only: no threshold here has been measured on a robot."""
import math
import time
from types import SimpleNamespace

import pytest

import agent_service
import handling_watch
import head_control
import home_body
import home_gestures


def until(done, seconds=5.0):
    end = time.time() + seconds
    while not done():
        if time.time() > end:
            return False
        time.sleep(0.02)
    return True


@pytest.fixture
def flags(monkeypatch, tmp_path):
    monkeypatch.setattr(handling_watch, "FLAG", str(tmp_path / "handled"))
    handling_watch.quiet(0.0, now=0.0)


def test_plan_p4_the_body_helper_refuses_a_cue_while_a_higher_move_holds_the_head_and_the_hold_expires(monkeypatch):
    monkeypatch.setenv("AGENT_MOTION_ORDER", "1")
    performed = []
    monkeypatch.setattr(home_gestures, "perform", lambda step, robot, manager: performed.append(step) or (step[1], step[2]))
    head = head_control.HeadController(head_control.NeverHolding, lambda robot, manager, yaw, pitch, duration, **kw: (yaw, pitch),
                                       (0.0, 0.0), arbiter=head_control.arbiter())
    head.move(None, None, 0.0, 0.0, 4.0, now=10.0, source="spoken")
    cues = home_gestures.CueRunner()
    assert cues.think(head.aim, 10.5, 8.0) is None
    assert home_body.run_due_cues(cues, head, None, None, 10.5) is None and performed == []
    cues = home_gestures.CueRunner()
    assert cues.think(head.aim, 14.5, 8.0) is None
    assert home_body.run_due_cues(cues, head, None, None, 14.5) is not None and len(performed) == 1


def push(present_left, goal=0.0):
    return {"antennas_position": [0.0, present_left], "target_antennas_position": [goal, goal], "control_mode": "enabled"}


def gestures_seen(monkeypatch, reads):
    """Run the agent's own antenna watch over the readings and return what it logged."""
    class Stop(Exception):
        pass

    clock, step, logs, pats = [1000.0], [0], [], []

    def sleep(seconds):
        clock[0] += seconds
        step[0] += 1
        if step[0] >= len(reads):
            raise Stop

    monkeypatch.setattr(agent_service, "log", logs.append)
    monkeypatch.setattr(agent_service, "get_json", lambda path, timeout=1: reads[step[0]])
    monkeypatch.setattr(agent_service, "lock_out_stock_startup", lambda: None)
    monkeypatch.setattr(agent_service, "note_pat", lambda: pats.append(clock[0]))
    monkeypatch.setattr(agent_service.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(agent_service.time, "sleep", sleep)
    monkeypatch.setitem(agent_service.AGENT_STATE, "asleep", False)
    comp = SimpleNamespace(handled=False, chirp=lambda name: None)
    comp.antenna_gesture = lambda gesture: agent_service.Companion.antenna_gesture(comp, gesture)
    with pytest.raises(Stop):
        agent_service.touch_watch(comp)
    seen = [line for line in logs if line.startswith("antenna gesture")]
    assert len(pats) == len(seen)
    return seen


def test_plan_p30_the_antenna_watch_tells_a_double_a_hold_and_both_apart(monkeypatch):
    monkeypatch.setenv("AGENT_ANTENNA_GESTURES", "1")
    rest, left = [push(0.0)] * 12, [push(1.0)] * 4
    assert gestures_seen(monkeypatch, rest + left + rest[:2] + left + rest) == ["antenna gesture: double (left)"]
    assert gestures_seen(monkeypatch, rest + [push(1.0)] * 16 + rest) == ["antenna gesture: hold (left)"]
    both = {"antennas_position": [1.0, 1.0], "target_antennas_position": [0.0, 0.0], "control_mode": "enabled"}
    assert gestures_seen(monkeypatch, rest + [both] * 4 + rest) == ["antenna gesture: both (both)"]


def sitting(accel):
    return {"control_mode": "enabled", "head_pose": {"roll": 0.0, "pitch": 0.0, "yaw": 0.0},
            "imu": {"accelerometer": list(accel), "gyroscope": [0.0, 0.0, 0.0], "quaternion": [1.0, 0.0, 0.0, 0.0], "temperature": 40.0}}


@pytest.mark.parametrize("switch", ["1", "0"])
def test_plan_p80_the_watch_learns_a_tilted_rest_and_holds_still_on_a_pull_from_it(monkeypatch, flags, switch):
    monkeypatch.setenv("AGENT_LEARNED_UP", switch)
    rest, now = (3.0, 0.0, 9.34), [(3.0, 0.0, 9.34)]
    logs = []
    actions = handling_watch.start(lambda path: sitting(now[0]), lambda *a, **k: None, lambda *a: None, logs.append,
                                   stream_url="")
    try:
        time.sleep(1.2)
        assert now[0] == rest and not handling_watch.blocked()
        now[0] = (5.0, 0.0, 8.8)
        assert until(handling_watch.feeling, 2.0) is (switch == "1"), logs
        assert not [line for line in logs if "error" in line]
    finally:
        actions.stop()


def test_plan_p86_a_head_held_off_its_command_goes_limp_and_comes_back_when_close(monkeypatch, flags):
    monkeypatch.setenv("AGENT_STALL_RELEASE", "1")
    import stall_watch

    monkeypatch.setattr(stall_watch.StallWatch.__init__, "__defaults__", (lambda: time.monotonic() * 20,))     # 20 times faster
    ran, logs = [], []
    monkeypatch.setattr(agent_service, "log", logs.append)
    monkeypatch.setattr(agent_service.daemon_link, "apps_python", lambda: "python-of-the-apps")
    monkeypatch.setattr(agent_service, "subprocess", SimpleNamespace(Popen=lambda argv, **kw: ran.append(argv), DEVNULL=-3))
    present = [30.0]
    actions = handling_watch.start(
        lambda path: {"control_mode": "enabled", "head_pose": {"yaw": math.radians(present[0])}, "target_head_pose": {"yaw": 0.0}},
        lambda *a, **k: None, lambda *a: None, logs.append, on_state=agent_service.state_hook(), stream_url="")
    try:
        assert until(lambda: ran)
        assert ran[0][0] == "python-of-the-apps" and "r.disable_motors(ids=['body_rotation', 'stewart_1'" in ran[0][2]
        time.sleep(0.5)
        assert len(ran) == 1
        present[0] = 0.0
        assert until(lambda: len(ran) > 1)
        assert "r.enable_motors(ids=['body_rotation'" in ran[1][2]
    finally:
        actions.stop()
