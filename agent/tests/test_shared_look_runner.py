import math
from types import SimpleNamespace

import shared_look_runner as runner
from shared_look_runner import SharedLookRunner, command, head_turn


def face(nose_dx=0.0, cx=320.0, size=100.0):
    return SimpleNamespace(bbox=(cx - size / 2, 100.0, size, size), right_eye=(cx - 25, 130.0),
                           left_eye=(cx + 25, 130.0), nose=(cx + nose_dx, 155.0))


class Cues:
    def __init__(self, reason=None):
        self.calls, self.reason = [], reason

    def start(self, cue, yaw, aim, now):
        self.calls.append((cue, yaw))
        return self.reason


class Held:
    """A policy that names one look on its third read."""

    def __init__(self):
        self.reads = []

    def step(self, now, sample, busy, company):
        self.reads.append((sample, busy, company))
        return object() if len(self.reads) == 3 else None


def test_head_turn_reads_the_side_from_the_nose():
    assert abs(head_turn(face(), 640)[0]) < 0.01
    right = head_turn(face(nose_dx=15), 640)[0]
    assert math.radians(20) < right < math.radians(45)
    assert head_turn(face(nose_dx=-15), 640)[0] == -right
    assert head_turn(face(size=20), 640) is None


def test_a_held_look_to_their_picture_right_glances_to_the_robots_right():
    cues, policy = Cues(), Held()
    r = SharedLookRunner(cues, policy)
    out = [r.step(t, [face(nose_dx=15)], 640, (0.0, 0.0)) for t in (0.0, 0.1, 0.3, 0.6)]
    assert out == [None, None, None, -30.0]
    assert cues.calls == [("notice", -30.0)]
    assert len(policy.reads) == 3              # the 0.1 s read was too soon


def test_a_busy_robot_and_a_refused_glance_move_nothing():
    cues, policy = Cues(reason="busy"), Held()
    r = SharedLookRunner(cues, policy)
    for t in (0.0, 0.3):
        r.step(t, [face(nose_dx=15)], 640, (0.0, 0.0), free=False)
    assert policy.reads == [(None, True, 0), (None, True, 0)]
    assert r.step(0.6, [face(nose_dx=15)], 640, (0.0, 0.0)) is None


def test_off_until_home_says_and_no_picture_when_on_demand():
    runner._known.clear()
    assert command({"robot.gaze_interest": True}) is None
    assert command({"robot.vision": "continual"})["on"] is False
    assert command({"robot.follow_gaze": True})["on"] is True
    assert command({"robot.vision": "on_demand"})["picture"] is False
    assert command({"robot.vision": "none"})["on"] is False
    runner._known.clear()


def test_default_policy_uses_the_quick_pacing():
    from maipai_bot_host.presence import shared_look
    import shared_look_runner as slr
    slr.SharedLookRunner(cues=None)
    assert shared_look.HOLD_MAX_S <= 0.5 and shared_look.DELAY_MAX_S <= 0.25
    assert shared_look.QUALIFY_SHARE >= 0.9
