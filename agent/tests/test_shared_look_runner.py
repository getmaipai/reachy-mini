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


# The face reading runs beside the motion loop. On the robot (2026-12-22) one read of a full 1280x720 picture took 0.59 s
# inside the loop, four times a second: the loop turned about once a second, a glance left a second late and came
# straight back, and look to wake's own detector slowed from 20 ms to 150 ms a picture.

class Frame:
    """A stand-in camera picture that only knows its size and how it was cut down."""

    def __init__(self, height, width):
        self.shape = (height, width, 3)

    def __getitem__(self, cut):
        rows, cols = cut[0], cut[1]
        return Frame(len(range(self.shape[0])[rows]), len(range(self.shape[1])[cols]))


def test_a_picture_is_cut_down_before_it_is_read():
    small = runner.shrink(Frame(720, 1280))
    assert small.shape[1] <= runner.READ_WIDTH and small.shape[1] >= 320
    assert runner.shrink(Frame(240, 320)).shape[:2] == (240, 320)       # a small picture is read as it is


def test_reading_faces_never_waits_in_the_motion_loop():
    import threading
    import time
    started, release, seen = threading.Event(), threading.Event(), []

    def detect(frame):
        seen.append(frame.shape[1])
        started.set()
        release.wait(5)             # a slow detector, as on the robot
        return ["a face"]

    reads = runner.FaceReads(lambda: Frame(720, 1280), detect, every_s=0.01)
    stopping = threading.Event()
    thread = threading.Thread(target=reads.run, args=(stopping,), daemon=True)
    thread.start()
    try:
        began = time.monotonic()
        reads.want(began)
        assert started.wait(5)
        assert reads.take(time.monotonic()) is None             # still reading: the loop gets nothing and goes on
        assert time.monotonic() - began < 2.0
        release.set()
        deadline = time.monotonic() + 5
        read = None
        while read is None and time.monotonic() < deadline:
            reads.want(time.monotonic())
            read = reads.take(time.monotonic())
            time.sleep(0.005)
        assert read is not None and read[0] == ["a face"]
        assert read[1] == seen[0] <= runner.READ_WIDTH          # the width the faces were measured in
    finally:
        release.set()
        stopping.set()
        thread.join(5)


def test_nothing_is_read_unless_the_loop_asks_and_an_old_read_is_dropped():
    import threading
    calls = []
    reads = runner.FaceReads(lambda: Frame(720, 1280), lambda frame: calls.append(1) or [], every_s=0.01)
    assert reads.read_once(now=10.0) is False and calls == []    # nobody asked
    reads.want(10.0)
    assert reads.read_once(now=10.1) is True and calls == [1]
    assert reads.take(10.2) is not None
    assert reads.take(10.2) is None                              # one read is used once
    reads.want(10.2)
    reads.read_once(now=10.3)
    assert reads.take(10.3 + runner.READ_FRESH_S + 0.1) is None  # too old to say where anyone looks now
    assert reads.read_once(now=10.2 + runner.WANT_S + 1.0) is False   # the loop stopped asking: the detector rests


def test_a_glance_stays_on_what_they_look_at_before_turning_back():
    import home_gestures
    cues = home_gestures.CueRunner()
    r = SharedLookRunner(cues, Held())
    for t in (0.0, 0.3):
        r.step(t, [face(nose_dx=15)], 640, (0.0, 0.0))
    assert r.step(100.6, [face(nose_dx=15)], 640, (0.0, 0.0)) == -30.0
    out, back = cues.steps[0][0], cues.steps[1][0]
    assert out == 100.6                                           # planned from the moment it was decided
    assert back - out >= 0.8 + home_gestures.NOTICE_HOLD_S - 1e-6
