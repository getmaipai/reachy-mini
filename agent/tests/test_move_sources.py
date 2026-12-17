"""Every head move is capped, named in the log, and never fights another program for the head.

Seen on a robot on 2026-12-16: a look-around program was run by hand while a conversation was awake. Its goto moves took the body
to -126 and 131 degrees, and each time one ended the kit's own target snapped the head back at over 100 degrees a second.
home.log had no line for any of it.
"""
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import home_body  # noqa: E402
import home_survey  # noqa: E402
import motion_gate  # noqa: E402


def test_every_source_is_capped_at_sixty_degrees_and_the_speed_ceiling():
    for source in ("face lock", "voice", "voice clear", "wake scan", "voice scan", "spoken", "recenter", "cue", "look up"):
        yaw, _pitch, seconds = home_body.plan_move(0.0, 0.0, 150.0, 0.0, 0.4, source)
        assert yaw == 60.0, source
        assert seconds >= 1.5 * 60.0 / motion_gate.CEILING_DEG_PER_S, source
    yaw, _pitch, seconds = home_body.plan_move(0.0, 0.0, 17.0, 0.0, 0.35, "face lock")
    assert yaw == 17.0 and seconds >= 1.5 * 17.0 / motion_gate.CEILING_DEG_PER_S


def test_only_a_voice_takes_the_head_past_ninety_degrees():
    assert home_body.FRONT_LIMIT_DEG == 90.0
    assert home_body.plan_move(80.0, 0.0, 140.0, 0.0, 0.4, "face lock")[0] == 90.0
    assert home_body.plan_move(-80.0, 0.0, -140.0, 0.0, 0.4, "wake scan")[0] == -90.0
    assert home_body.plan_move(80.0, 0.0, 140.0, 0.0, 0.4, "voice")[0] == 140.0
    assert home_body.plan_move(80.0, 0.0, 140.0, 0.0, 0.4, "voice clear")[0] == 140.0
    assert home_body.plan_move(80.0, 0.0, 140.0, 0.0, 0.4, "spoken")[0] == 140.0       # "turn around", asked aloud
    # A voice took the head to 120: a face lock may stay there or come back in, never go further out.
    assert home_body.plan_move(120.0, 0.0, 130.0, 0.0, 0.4, "face lock")[0] == 120.0
    assert home_body.plan_move(120.0, 0.0, 110.0, 0.0, 0.4, "face lock")[0] == 110.0
    assert home_body.plan_move(-120.0, 0.0, -135.0, 0.0, 0.4, "recenter")[0] == -120.0


def test_the_log_line_names_the_source_and_both_angles():
    line = home_body.move_log("face lock", -7.2, 9.8, -8.0, 0.57)
    assert line.startswith("move: face lock ")
    assert "-7.2" in line and "9.8" in line and "0.6 s" in line


def test_every_move_in_the_loop_names_its_source():
    source = open(os.path.join(os.path.dirname(__file__), "..", "home_body.py")).read()
    calls = re.findall(r"head_owner\.move\(robot, manager,[^\n]*", source)
    assert len(calls) >= 8
    assert [call for call in calls if "source=" not in call] == []
    gestures = open(os.path.join(os.path.dirname(__file__), "..", "home_gestures.py")).read()
    assert [call for call in re.findall(r"move_head\(robot, manager,[^\n]*", gestures) if "source=" not in call] == []


def test_another_programs_move_is_followed_not_fought():
    outside = home_body.OutsideMove()
    assert outside.update(10.0, -12.0, -7.0, own_until=5.0) is False        # 5 degrees off: breathing, wobble, a settling move
    assert outside.active is False
    assert outside.update(10.1, -60.0, -7.0, own_until=5.0) is True         # 53 degrees off with no move of our own: someone else has it
    assert outside.active is True
    assert outside.update(10.2, -70.0, -60.0, own_until=5.0) is False       # followed a moment ago
    assert outside.update(10.5, -95.0, -60.0, own_until=5.0) is True        # still being moved: follow again
    assert outside.update(11.0, -94.0, -95.0, own_until=5.0) is False       # back in step
    assert outside.active is False


def test_our_own_move_under_way_is_not_taken_for_another_program():
    outside = home_body.OutsideMove()
    assert outside.update(10.0, 0.0, 60.0, own_until=12.5) is False         # our own 60 degree move has just begun
    assert outside.active is False
    assert outside.update(13.0, 58.0, 60.0, own_until=12.5) is False


def test_a_conversation_under_way_is_found_by_its_body_helper():
    class Done:
        def __init__(self, code):
            self.returncode = code

    asked = []

    def run(args, **_kwargs):
        asked.append(args)
        return Done(0)

    assert motion_gate.conversation_running(run=run) is True
    assert asked and asked[0][0] == "pgrep" and "home_bod[y].py" in asked[0][-1]
    assert motion_gate.conversation_running(run=lambda *_a, **_k: Done(1)) is False

    def missing(*_a, **_k):
        raise FileNotFoundError("pgrep")

    assert motion_gate.conversation_running(run=missing) is False


def test_the_look_around_refuses_to_start_during_a_conversation():
    with pytest.raises(RuntimeError) as refused:
        home_survey.refuse_during_conversation(running=lambda: True)
    text = str(refused.value)
    assert "conversation" in text and "sleep" in text           # what went wrong, and what to do
    assert home_survey.refuse_during_conversation(running=lambda: False) is None
