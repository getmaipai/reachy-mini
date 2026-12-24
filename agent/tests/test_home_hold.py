"""A face the robot has found keeps the head: a voice from somewhere else (a TV, a loudspeaker) does not pull it away."""
import json
import math
import sys
import time

import pytest

import home_body

from test_turn_to import run_main

FACE = (0.0, 0.12)          # in the middle of the picture: the robot is looking at them


def wait_for(check, seconds=5.0):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(0.01)
    return check()


# ---------------------------------------------------------------- the rule by itself


def test_nothing_is_held_until_a_face_is_seen():
    import home_hold

    hold = home_hold.FaceHold()
    assert hold.holding(100.0) is False
    assert hold.refuses(90.0, 100.0) is False


def test_a_seen_face_refuses_a_turn_to_somewhere_else():
    import home_hold

    hold = home_hold.FaceHold()
    hold.see(FACE, 100.0)
    assert hold.holding(100.5) is True
    assert hold.refuses(60.0, 100.5) is True
    assert hold.refuses(-60.0, 100.5) is True


def test_a_voice_from_where_the_held_face_is_may_still_turn_the_head():
    import home_hold

    hold = home_hold.FaceHold()
    hold.see(FACE, 100.0)
    assert hold.refuses(home_hold.HOLD_NEAR_DEG - 1.0, 100.5) is False
    assert hold.refuses(-(home_hold.HOLD_NEAR_DEG - 1.0), 100.5) is False


def test_the_hold_ends_when_the_face_has_been_gone_for_the_set_time():
    import home_hold

    hold = home_hold.FaceHold()
    hold.see(FACE, 100.0)
    hold.see(None, 101.0)                                   # an empty look does not refresh it
    assert hold.holding(100.0 + home_hold.HOLD_LOST_S - 0.1) is True
    assert hold.holding(100.0 + home_hold.HOLD_LOST_S + 0.1) is False
    assert hold.refuses(60.0, 100.0 + home_hold.HOLD_LOST_S + 0.1) is False


def test_seeing_the_face_again_keeps_the_hold_going():
    import home_hold

    hold = home_hold.FaceHold()
    hold.see(FACE, 100.0)
    hold.see(FACE, 100.0 + home_hold.HOLD_LOST_S - 0.5)
    assert hold.holding(100.0 + home_hold.HOLD_LOST_S + 1.0) is True


def test_clear_ends_the_hold_at_once():
    import home_hold

    hold = home_hold.FaceHold()
    hold.see(FACE, 100.0)
    hold.clear()
    assert hold.holding(100.1) is False


def test_the_numbers_are_in_a_sane_range():
    import home_hold

    assert 2.0 <= home_hold.HOLD_LOST_S <= 8.0              # long enough for a blink or a turned head, short enough to let go
    assert 10.0 <= home_hold.HOLD_NEAR_DEG <= 30.0


# ---------------------------------------------------------------- in the motion loop


def start(monkeypatch, face):
    """Run the body helper with a face finder that returns whatever seen["face"] holds."""
    holder, seen = {}, {"face": face}
    run_main(monkeypatch, [json.dumps({"command": "listening"})], holder)
    monkeypatch.setattr(sys.modules["home_body"], "face_target", lambda: seen["face"])
    manager = holder["manager"]
    assert manager is not None
    time.sleep(0.6)                                         # a few looks at the picture
    assert manager.moves == []
    return manager, sys.stdin, seen


def test_a_voice_from_elsewhere_does_not_pull_the_head_off_a_held_face(monkeypatch, capsys):
    manager, stdin, _ = start(monkeypatch, FACE)
    stdin.lines.append(json.dumps({"command": "turn_to", "yaw": 60.0}))
    time.sleep(0.8)
    assert manager.moves == []
    assert "turn: skipped (holding a face)" in capsys.readouterr().err


def test_a_voice_turns_the_head_when_no_face_is_held(monkeypatch):
    manager, stdin, _ = start(monkeypatch, None)
    stdin.lines.append(json.dumps({"command": "turn_to", "yaw": 60.0}))
    assert wait_for(lambda: len(manager.moves) >= 2)
    assert manager.moves[0].target_head_pose == pytest.approx((0, 0, 0, 0, home_body.HOME_PITCH_DEG, 60.0))


def test_a_voice_from_near_the_held_face_still_turns_the_head(monkeypatch):
    manager, stdin, _ = start(monkeypatch, FACE)
    stdin.lines.append(json.dumps({"command": "turn_to", "yaw": 12.0}))
    assert wait_for(lambda: len(manager.moves) >= 2)
    assert manager.moves[0].target_head_pose == pytest.approx((0, 0, 0, 0, 0, 12.0))


def test_the_head_turns_again_once_the_face_has_been_gone_long_enough(monkeypatch):
    from maipai_bot_host.presence import face_hold   # the rule lives in commons; the agent's home_hold re-exports it

    monkeypatch.setattr(face_hold, "HOLD_LOST_S", 0.5)
    manager, stdin, seen = start(monkeypatch, FACE)
    seen["face"] = None
    time.sleep(1.0)
    stdin.lines.append(json.dumps({"command": "turn_to", "yaw": 60.0}))
    assert wait_for(lambda: len(manager.moves) >= 2)
    assert manager.moves[0].target_head_pose == pytest.approx((0, 0, 0, 0, home_body.HOME_PITCH_DEG, 60.0))


def test_a_refused_voice_does_not_start_a_look_around_when_the_face_flickers(monkeypatch):
    manager, stdin, seen = start(monkeypatch, FACE)
    stdin.lines.append(json.dumps({"command": "turn_to", "yaw": 60.0}))
    time.sleep(0.4)
    seen["face"] = None                                     # the finder misses the face for a moment
    time.sleep(1.0)
    seen["face"] = FACE
    time.sleep(0.4)
    assert manager.moves == []                              # a look-around would queue a move (other tests' threads share stderr, so moves are the proof)


def test_a_cue_from_home_still_turns_the_head_while_a_face_is_held(monkeypatch):
    manager, stdin, _ = start(monkeypatch, FACE)
    stdin.lines.append(json.dumps({"command": "cue", "cue": "offer", "bearing_rad": math.pi / 4}))    # Home decides who is talked to
    assert wait_for(lambda: len(manager.moves) >= 2)
    assert manager.moves[0].target_head_pose == pytest.approx((0, 0, 0, 0, 0, 45.0))
