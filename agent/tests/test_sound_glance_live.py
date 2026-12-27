"""PERCEPT-55: a sound that is not speech (a bark, a door, a crash) turns the head toward it and back, through the real path:
Home's command, the client, the body helper loop, the head owner."""
import json
import math
import sys
import time

import pytest

from maipai_bot_host.presence import idle_gaze as gaze  # the policy is shared; its constants live there
import home_body
import home_client
import home_gestures
from test_home_cue_wiring import FakeProc, start, wait_for
from test_turn_to import run_main


def voice():
    v = home_client.HomeVoice()
    v.body = home_client.BodyFeatures(enabled=True)
    v.body.proc = FakeProc()
    return v


def lines_of(v):
    out = []
    while not v.body.lines.empty():
        out.append(json.loads(v.body.lines.get_nowait()))
    return out


def quiet(monkeypatch):
    monkeypatch.setattr(gaze, "GAP_S", (1000.0, 2000.0))           # no looks about of its own in these tests
    monkeypatch.setattr(home_gestures, "SOUND_HOLD_S", 0.3)


def start_with_a_face(monkeypatch):
    """Like start(), but a face is in view, so the loop's own face lock may move the head a little at once."""
    holder = {}
    run_main(monkeypatch, [json.dumps({"command": "listening"})], holder)
    assert holder["manager"] is not None
    return holder["manager"], sys.stdin


def yaws(manager):
    return [move.target_head_pose[5] for move in manager.moves if move.duration != float("inf")]


def test_a_sound_from_home_turns_the_head_to_it_and_back(monkeypatch):
    quiet(monkeypatch)
    v = voice()
    assert v.perform_command({"type": "command", "name": "glance_sound", "yaw_deg": -50.0, "kind": "bark"}) is True
    sent = lines_of(v)
    assert sent == [{"command": "sound", "yaw_deg": -50.0}]
    manager, stdin = start(monkeypatch)
    stdin.lines.extend(json.dumps(line) for line in sent)
    assert wait_for(lambda: len(yaws(manager)) >= 2, 8.0)
    out, back = yaws(manager)[:2]
    assert out == pytest.approx(-50.0, abs=1.0)
    assert back == pytest.approx(0.0, abs=1.0)                      # and it is looking where it was before


def test_a_sound_with_no_bearing_uses_the_last_direction_the_microphones_read(monkeypatch):
    v = voice()
    assert v.perform_command({"type": "command", "name": "glance_sound", "kind": "door"}) is False      # nothing heard, nowhere to look
    v.body.note_direction(time.monotonic(), 30.0)
    assert v.perform_command({"type": "command", "name": "glance_sound", "kind": "door"}) is True
    assert lines_of(v) == [{"command": "sound", "yaw_deg": 30.0}]


def test_a_nonsense_bearing_is_ignored_and_a_far_one_is_clamped(monkeypatch):
    v = voice()
    assert v.perform_command({"type": "command", "name": "glance_sound", "yaw_deg": "left"}) is False
    assert lines_of(v) == []
    assert v.perform_command({"type": "command", "name": "glance_sound", "yaw_deg": 500.0}) is True
    assert lines_of(v) == [{"command": "sound", "yaw_deg": home_client.LOOK_YAW_MAX_DEG}]


def test_with_a_face_held_a_sound_glances_then_returns(monkeypatch):
    quiet(monkeypatch)
    tick = [0]

    def face(opener=None):
        tick[0] += 1
        return (0.0, 0.001 * (tick[0] % 5))

    monkeypatch.setattr(home_body, "face_target", face)
    manager, stdin = start_with_a_face(monkeypatch)
    time.sleep(0.5)                                                # the face is held by now
    stdin.lines.append(json.dumps({"command": "sound", "yaw_deg": -50.0}))
    assert wait_for(lambda: any(yaw < -40.0 for yaw in yaws(manager)), 4.0)
    assert wait_for(lambda: abs(yaws(manager)[-1]) < 10.0, 4.0)


def test_sound_cancels_a_pending_voice_search_and_glances_back(monkeypatch, capsys):
    quiet(monkeypatch)
    monkeypatch.setenv("AGENT_SCAN", "1")
    manager, stdin = start(monkeypatch)
    stdin.lines.extend((json.dumps({"command": "scan", "explicit": True}),
                        json.dumps({"command": "sound", "yaw_deg": 40.0})))
    assert wait_for(lambda: len(yaws(manager)) >= 2, 6.0)
    seen = yaws(manager)
    assert max(seen) > 30.0
    assert max(seen) <= 45.0
    assert wait_for(lambda: abs(yaws(manager)[-1]) <= 6.0, 6.0)
    assert "turn: scanning" not in capsys.readouterr().err


def test_sound_outward_step_runs_with_a_face_held_and_returns(monkeypatch, capsys):
    quiet(monkeypatch)
    monkeypatch.setenv("AGENT_SCAN", "1")
    tick = [0]

    def face(opener=None):
        tick[0] += 1
        return (0.0, 0.001 * (tick[0] % 5))

    monkeypatch.setattr(home_body, "face_target", face)
    manager, stdin = start_with_a_face(monkeypatch)
    time.sleep(0.5)
    stdin.lines.append(json.dumps({"command": "sound", "yaw_deg": 40.0}))
    assert wait_for(lambda: len(yaws(manager)) >= 2, 6.0)
    assert any(yaw == pytest.approx(40.0, abs=1.0) for yaw in yaws(manager))
    assert wait_for(lambda: abs(yaws(manager)[-1]) <= 6.0, 6.0)
    assert "refused" not in capsys.readouterr().err


def test_a_sound_outranks_a_look_about_and_the_head_returns_to_where_it_rested():
    cues = home_gestures.CueRunner()
    assert cues.start("about", 40.0, (0.0, 0.0), 100.0) is None
    cues.due(100.0)                                                # the turn to the side was made
    assert cues.start("sound", -50.0, (40.0, 0.0), 101.9) is None  # the head is now at 40, resting was 0
    (_at, outward), (_back_at, back) = cues.steps
    assert outward[1] == -50.0 and back[1] == 0.0                  # it goes back to rest, not to where it had been looking


def test_the_body_helper_reads_a_sound_line_as_a_cue_with_its_bearing():
    cue = home_body.cue_command({"command": "sound", "yaw_deg": -50.0})
    assert cue[:2] == ("cue", "sound")
    assert home_gestures.bearing_yaw_deg(cue[2]) == pytest.approx(-50.0)
    assert home_body.cue_command({"command": "sound", "yaw_deg": float("nan")}) is None
    assert home_body.cue_command({"command": "sound"}) is None
