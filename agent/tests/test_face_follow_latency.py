"""The head must follow without falling behind.

Measured on the robot, 2026-12-20: the daemon makes a new face reading every 100 ms (p95 141), the detector takes 41 ms,
and the rest of the delay was ours: a 150 ms poll, two looks needed after every correction, and a glide 0.44 s behind.
"""
import io
import json

import home_body
import humane_move


def reading(x, y, ts):
    body = json.dumps({"face_target": {"detected": True, "x": x, "y": y, "ts": ts}}).encode()
    return home_body.face_target(opener=lambda url, timeout: io.BytesIO(body))


def test_a_reading_carries_the_daemons_time_and_still_compares_by_place():
    a, b = reading(0.5, 0.1, 10.0), reading(0.5, 0.1, 10.1)
    assert a.ts == 10.0 and a == b == (0.5, 0.1)


def test_the_same_reading_polled_again_is_not_a_second_look():
    steer = home_body.FaceSteer(chasing=True)
    first = reading(0.6, 0.1, 10.0)
    assert steer.update(first) is None
    assert steer.update(reading(0.6, 0.1, 10.0)) is None            # the same frame again
    assert steer.update(reading(0.6, 0.1, 10.1)) is not None        # a new frame confirms it
    assert steer.update(reading(0.6, 0.1, 10.1)) is None
    assert steer.update(reading(0.55, 0.1, 10.2)) is not None       # and each new one corrects at once


def test_it_polls_faster_than_the_detector():
    assert home_body.FACE_POLL_S <= 0.05


def test_two_looks_taken_during_a_glide_do_not_add_up(monkeypatch):
    monkeypatch.setattr(home_body.time, "monotonic", lambda: 100.5)
    home_body._poses.clear()
    home_body._poses.extend([(100.0, 0.0, -8.0), (100.2, 3.0, -8.0), (100.5, 9.0, -8.0)])
    lead = home_body.FaceLead()
    goal = home_body.follow_goal((10.0, -8.0), (10.0, 0.0), 100.0 + home_body.FRAME_AGE_S, (9.0, -16.0), lead)
    assert goal is None                                             # seen from 0, 10 off: already asked for


def test_a_look_is_added_to_where_the_head_was_when_the_frame_was_taken(monkeypatch):
    monkeypatch.setattr(home_body.time, "monotonic", lambda: 100.5)
    home_body._poses.clear()
    home_body._poses.extend([(100.0, 4.0, -8.0), (100.5, 12.0, -8.0)])
    goal = home_body.follow_goal((12.0, -8.0), (10.0, 0.0), 100.1 + home_body.FRAME_AGE_S, (12.0, -16.0), home_body.FaceLead())
    assert goal == (14.0, -8.0)                                     # 4 + 10, not 12 + 10; an axis with no step keeps its aim


def test_without_a_history_it_steers_as_before():
    home_body._poses.clear()
    goal = home_body.follow_goal((0.0, -8.0), (6.0, 0.0), 100.0, (0.0, -16.0), home_body.FaceLead())
    assert goal == home_body.face_goal((0.0, -8.0), (6.0, 0.0), (0.0, -16.0))


def test_a_moving_face_is_led_and_the_lead_is_capped():
    lead = home_body.FaceLead()
    assert lead.ahead(0.0, 1.0) == 0.0
    out = [lead.ahead(2.0 * i, 1.0 + 0.1 * i) - 2.0 * i for i in range(1, 8)]      # 20 degrees a second
    assert 1.0 < out[-1] <= home_body.LEAD_MAX_DEG
    assert lead.ahead(14.0, 9.0) == 14.0                            # after a gap, no old speed is carried


def test_the_glide_stays_close_behind_a_walking_person():
    glider, dt = humane_move.Glider(0.0), 0.01
    goal = 0.0
    for _ in range(300):
        goal += 20.0 * dt                                           # 20 degrees a second
        glider.step(goal, dt)
    assert (goal - glider.pos) / 20.0 <= 0.3
