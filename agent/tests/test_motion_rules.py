"""Parts of plan rows P4, P44, P80 and P86 in the running kit. P4, P80 and P86 are proven end to end in test_plan_rows_running_kit.py."""
import math
import threading

import agent_service
import handling_watch
import head_control
import home_body
import stall_watch


class Clock:
    now = 100.0

    def __call__(self):
        return self.now


def test_p4_part_the_kits_head_owner_refuses_a_lesser_move_when_the_order_is_on(monkeypatch):
    monkeypatch.delenv("AGENT_MOTION_ORDER", raising=False)
    assert head_control.arbiter() is None
    monkeypatch.setenv("AGENT_MOTION_ORDER", "1")
    moves = []
    head = head_control.HeadController(head_control.NeverHolding, None, (0.0, 0.0), arbiter=head_control.arbiter())
    for source in ("alarm", "cue", "sway"):
        head.run(source, lambda source=source: moves.append(source) or (0.0, 0.0), now=10.0)
    assert moves == ["alarm"]


def test_p44_part_the_approach_watch_notes_a_visit_once_without_flapping(monkeypatch, capsys):
    widths = iter([0.2, 0.10, 0.2, 0.10, 0.05, 0.10])
    monkeypatch.setattr(home_body, "perk_antennas", lambda: None)
    monkeypatch.setattr(home_body.ApproachDetector, "update", lambda *a: False)
    stopping = threading.Event()
    left = [6]

    def wait(_s):
        left[0] -= 1
        return left[0] < 0

    stopping.wait = wait
    home_body.approach_watch(lambda: next(widths), stopping)
    said = capsys.readouterr().err
    assert said.count("came close") == 1 and said.count("left") == 1


def _state(present_deg=0.0, target_deg=0.0, mode="enabled"):
    return {"head_pose": {"yaw": math.radians(present_deg)}, "target_head_pose": {"yaw": math.radians(target_deg)},
            "control_mode": mode}


def test_p86_part_a_stalled_head_goes_limp_and_comes_back_only_when_close():
    clock, calls = Clock(), []
    watch = stall_watch.StallWatch(lambda ids: calls.append("limp"), lambda ids: calls.append("hold"), lambda: False, clock)

    def run(seconds, **kw):
        for _ in range(int(seconds * 10)):
            clock.now += 0.1
            watch.observe(_state(**kw))

    run(8.0, present_deg=30.0)
    assert calls == ["limp"]
    run(5.0, present_deg=20.0)
    assert calls == ["limp"]
    run(3.0)
    assert calls == ["limp", "hold"]


def test_p86_part_the_agent_hooks_the_watch_only_when_turned_on(monkeypatch):
    monkeypatch.delenv("AGENT_STALL_RELEASE", raising=False)
    assert agent_service.state_hook() is agent_service.note_bearing
    monkeypatch.setenv("AGENT_STALL_RELEASE", "1")
    assert agent_service.state_hook() is not agent_service.note_bearing


def test_p80_part_a_pull_from_the_learned_rest_holds_still_and_leaves_the_motors(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENT_LEARNED_UP", "1")
    monkeypatch.setattr(handling_watch, "FLAG", str(tmp_path / "handled"))
    handling_watch.quiet(0.0, now=0.0)

    class Monitor:
        def update(self, reading, now):
            return None

    class Actions:
        def apply(self, report, on):
            pass

        def first_sign(self):
            pass

    from maipai_bot_host.presence.handling import ImuReading, to_body_frame

    watch = handling_watch.Watch(Monitor(), Actions(), to_body_frame)

    def feed(accel, start, count):
        for i in range(count):
            reading = ImuReading(accelerometer=accel, gyroscope=(0.0, 0.0, 0.0), quaternion=(1.0, 0.0, 0.0, 0.0), temperature_c=40.0)
            watch.step({"control_mode": "enabled"}, reading, (0.0, 0.0, 0.0), start + i * 0.05)

    feed((0.0, 0.0, 9.81), 10.0, 40)
    assert not handling_watch.blocked()
    feed((2.0, 0.0, 9.6), 12.0, 20)
    assert handling_watch.feeling()
