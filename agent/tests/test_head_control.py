"""One owner for the head. The three faults the owner saw on 2026-12-17: it did not turn to the voice that woke it, it said
it saw someone while pointed elsewhere, and it turned away after locking on a face."""
import inspect
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import head_control  # noqa: E402
import home_body  # noqa: E402
import home_client  # noqa: E402
import home_hold  # noqa: E402


def controller(face_at=None):
    hold = home_hold.FaceHold()
    if face_at is not None:
        hold.see((0.0, 0.0), face_at)
    moves = []

    def mover(robot, manager, yaw, pitch, duration, **kwargs):
        moves.append((kwargs.get("source"), yaw, pitch))
        return yaw, pitch

    return head_control.HeadController(hold, mover, aim=(0.0, -8.0)), moves


@pytest.mark.parametrize("source", ["voice", "look up", "recenter", "wake scan", "voice scan"])
def test_nothing_on_its_own_pulls_the_head_off_a_face_in_view(source):
    head, moves = controller(face_at=100.0)
    assert head.move(None, None, 60.0, -20.0, 1.0, now=100.5, source=source) == (0.0, -8.0)
    assert moves == []


def test_the_face_lock_and_a_spoken_command_still_move_it():
    head, moves = controller(face_at=100.0)
    head.move(None, None, 5.0, -10.0, 0.5, now=100.5, source="face lock")
    head.move(None, None, 90.0, -8.0, 2.0, now=100.6, source="spoken")
    assert [m[0] for m in moves] == ["face lock", "spoken"]
    assert head.aim == (90.0, -8.0)


def test_only_a_clear_speaker_well_to_the_side_takes_it_from_a_face():
    head, _ = controller(face_at=100.0)
    assert head.refusal("voice clear", 100.5, 30.0) == "holding a face"
    assert head.refusal("voice clear", 100.5, 70.0) is None


def test_with_no_face_every_source_may_move():
    head, moves = controller()
    head.move(None, None, 60.0, -8.0, 1.0, now=100.0, source="voice")
    assert moves == [("voice", 60.0, -8.0)]


def test_a_face_reading_that_never_changes_is_not_a_face_in_view():
    live = head_control.LiveFace()
    assert live.reading((0.2, 0.1), 100.0) == (0.2, 0.1)
    assert live.reading((0.2, 0.1), 102.0) == (0.2, 0.1)
    assert live.reading((0.2, 0.1), 104.0) is None                  # the finder is repeating its last answer
    assert live.reading((0.21, 0.1), 104.2) == (0.21, 0.1)          # it moved: someone is there
    assert live.reading(None, 104.4) is None


def test_the_voice_that_woke_it_turns_the_head():
    body = home_client.BodyFeatures(enabled=True)
    body.proc = type("P", (), {"poll": lambda self: None})()
    body.turn_to_wake({"angle": 0.07, "speech_detected": False}, {"head_pose": {"yaw": 0.0}}, 100.0)
    sent = []
    while not body.lines.empty():
        sent.append(body.lines.get_nowait())
    assert any('"turn_to"' in line and '"yaw": 85.9' in line for line in sent)


def test_only_the_controller_moves_the_head():
    main = inspect.getsource(home_body.main)
    assert not re.findall(r"(?<![.\w])move_head\(", main)
    assert "HeadController(hold, move_head" in main
