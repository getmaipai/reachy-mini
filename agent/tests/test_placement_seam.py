"""Where the robot stands (owner report 2026-12-25: wherever it was put down it said it could see everyone's feet).

The body reads two numbers per look at a face (the head's tilt and where the face sits in the picture); the shared estimator
judges them. A known placement rides with the scene picture the real camera loop posts; unknown sends nothing.
"""
import os
import sys
import threading

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import home_body  # noqa: E402
import placement_seam  # noqa: E402
from test_look_now import Clock, FakeCamera, FakeResponse, FrameStopping  # noqa: E402


def looked(pitches, held=lambda: False, y=0.0, gap=3.0, start=0.0):
    standing = placement_seam.Standing(held)
    for index, pitch in enumerate(pitches):
        standing.see(start + index * gap, (0.0, y), pitch)
    return standing


def test_from_the_floor_every_face_is_far_above_the_camera():
    found = looked([-33.0, -36.0, -31.0, -38.0, -35.0]).placement()       # nose up 31 to 38 degrees to meet a face
    assert found.surface == "low" and found.confidence > 0.5


def test_from_a_table_a_face_is_about_level():
    found = looked([-4.0, -6.0, 2.0, -3.0]).placement()
    assert found.surface == "raised" and found.confidence > 0.5


def test_in_between_it_does_not_know_and_sends_nothing():
    standing = looked([-18.0, -20.0, -16.0, -22.0])
    assert standing.placement().surface == "unknown" and standing.query() == ""


def test_too_few_looks_and_faces_off_center_say_nothing():
    assert looked([-35.0, -35.0, -35.0]).query() == ""
    assert looked([-35.0] * 6, y=0.8).query() == ""            # a face at the picture's edge is not counted


def test_a_hand_on_the_robot_forgets_where_it_stood():
    held = [False]
    standing = looked([-35.0] * 5, held=lambda: held[0])
    assert "placement=low" in standing.query()
    held[0] = True
    assert standing.query() == ""
    held[0] = False
    assert standing.query() == ""                              # set down somewhere: unknown until it has looked again


def test_looks_long_apart_start_again():
    standing = looked([-35.0] * 5)
    standing.see(5 * 3.0 + placement_seam.STALE_S + 1, (0.0, 0.0), -3.0)       # carried while nothing watched
    assert standing.query() == ""


def test_the_camera_loop_sends_a_known_placement_with_the_picture_and_nothing_when_unknown(monkeypatch):
    assert home_body.frame_url("https://h/x?purpose=scene", 1, lambda: "") == "https://h/x?purpose=scene&people=1"
    known = looked([-35.0] * 5)
    posted = []

    def run(placement):
        clock = Clock()
        monkeypatch.setattr(home_body.urllib.request, "urlopen", lambda request, **kw: posted.append(request.full_url) or FakeResponse(b"{}"))
        monkeypatch.setattr(home_body.home_pair, "ssl_context", lambda: None)
        monkeypatch.setattr(home_body.time, "monotonic", clock)
        home_body.run_camera(FakeCamera(), "https://home.example.com", "cookie=x", FrameStopping(2, clock, 1.0), robot=None, commands=None,
                             look_now=threading.Event(), placement=placement)

    run(known.query)
    assert posted and all("placement=low&placement_confidence=0." in url for url in posted)
    posted.clear()
    run(looked([-18.0] * 5).query)
    assert posted and not any("placement" in url for url in posted)

