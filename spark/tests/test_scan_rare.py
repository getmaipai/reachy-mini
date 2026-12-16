"""The camera must look where faces are (slightly up), and a scan is rare: only when addressed, no face for 60 s, once a minute."""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import home_body  # noqa: E402
import motion_gate  # noqa: E402


def test_pitch_down_is_positive_so_looking_up_is_negative():
    """Rotation about the side axis: a positive pitch tips the nose down. The code's own face steering agrees."""
    a = math.radians(10.0)
    pose = [[math.cos(a), 0, math.sin(a), 0], [0, 1, 0, 0], [-math.sin(a), 0, math.cos(a), 0], [0, 0, 0, 1]]
    assert home_body.facing(pose)[1] == np.float64(10.0) or abs(home_body.facing(pose)[1] - 10.0) < 1e-6
    steer = home_body.FaceSteer(chasing=True)
    steer.update((0.0, 0.5))
    step = steer.update((0.0, 0.5))                       # a face low in the picture: look down
    assert step is not None and step[1] > 0


def test_every_scan_and_the_home_pose_look_slightly_up():
    # Camera about 0.95 m up, a seated adult's eyes about 1.2 m, 1 to 2 m away: 7 to 14 degrees above level.
    assert -12.0 <= home_body.HOME_PITCH_DEG <= -5.0
    assert home_body.SCAN_PITCH_DEG == home_body.HOME_PITCH_DEG
    assert motion_gate.PITCH_MIN_DEG <= home_body.HOME_PITCH_DEG
    search = home_body.Search()
    search.begin(0.0, 100.0, None, "x")
    steps = list(search.steps)
    assert all(p == home_body.HOME_PITCH_DEG for _, p in steps[:-1])
    assert steps[-1] == (0.0, home_body.HOME_PITCH_DEG)
    assert home_body.WakeScan(started=0.0).target() == (0.0, home_body.HOME_PITCH_DEG)
    center = home_body.Recenter(start=0.0)
    assert center.update(25.0, None, (40.0, 0.0), False) == (0.0, home_body.HOME_PITCH_DEG)


def test_a_voice_scan_needs_no_face_for_sixty_seconds():
    search = home_body.Search()
    assert search.begin(0.0, 100.0, None, "x", face_seen_at=70.0) is None       # a face 30 s ago
    assert search.begin(0.0, 100.0, None, "x", face_seen_at=30.0) is not None   # 70 s ago
    other = home_body.Search()
    assert other.begin(0.0, 100.0, None, "x", face_seen_at=None) is not None    # never seen


def test_a_trace_of_sentences_never_scans_more_than_once_a_minute():
    """Five minutes of addressed sentences every 6 s with no face (the traces never saw one): few scans, none close together."""
    search = home_body.Search()
    begins = []
    now = 100.0
    while now < 400.0:
        if search.begin(-30.0, now, None, "readings weak", face_seen_at=None):
            begins.append(now)
            t = now
            while search.steps:                             # let it run to its ten-second box and the way home
                t += 0.2
                search.next(None, t)
            now = t
        now += 6.0
    assert 1 <= len(begins) <= 5
    assert all(b - a >= 60.0 for a, b in zip(begins, begins[1:])), begins


def test_each_scan_stop_is_logged_with_faces_and_pitch():
    line = home_body.scan_log("wake", 85.0, -8.0, 0)
    assert line == "scan: wake stop yaw=85 pitch=-8 faces=0"
