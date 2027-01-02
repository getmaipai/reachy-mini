"""A hold Home asked for with aim outranks every local mover, from the command until the hold ends.

Seen on a robot: a voice turn and a voice scan took the head away during an aim, and it ended 112 degrees off. The fake head
here never moves, which is what the log showed too (another program had it), so the "outside" follow is exercised as well."""
import json
import sys
import threading

import pytest

import home_body
from test_home_cue_wiring import start, wait_for

AIM = {"command": "aim", "aim_id": "a1", "yaw_deg": -60.0, "max_deg_per_s": 30.0, "hold_s": 60.0}


def pause(seconds):
    threading.Event().wait(seconds)


def yaws(manager):
    return [round(move.target_head_pose[5], 1) for move in manager.moves if move.duration != float("inf")]


def sdk_modules():
    return {name: module for name, module in sys.modules.items() if name.split(".")[0].startswith("reachy_mini")}


@pytest.fixture
def body(monkeypatch):
    before = sdk_modules()
    monkeypatch.setattr(home_body, "MOVE_SETTLE_S", 0.1)
    monkeypatch.setattr(home_body, "face_target", lambda opener=None: None)
    manager, stdin = start(monkeypatch)

    def send(*items):
        stdin.lines.extend(json.dumps(item) for item in items)

    yield manager, send
    send({"command": "quit"})
    pause(0.3)
    for name in sdk_modules():              # the fake SDK must not reach the tests that load the real one
        del sys.modules[name]
    sys.modules.update(before)


def aim(manager, send, **changes):
    send({**AIM, **changes})
    assert wait_for(lambda: yaws(manager) == [-60.0], 10.0), yaws(manager)


def test_a_voice_turn_while_the_head_is_still_on_its_way_is_refused(body):
    manager, send = body
    aim(manager, send)
    send({"command": "turn_to", "yaw": 60.0, "clear": True})
    pause(1.0)
    assert yaws(manager) == [-60.0]


def test_speech_does_not_end_the_hold_and_the_next_voice_turn_is_refused(body):
    manager, send = body
    aim(manager, send)
    pause(4.0)                              # the move is over: the hold is counting
    send({"command": "hearing"}, {"command": "turn_to", "yaw": 60.0, "clear": True})
    pause(1.0)
    assert yaws(manager) == [-60.0]


def test_a_voice_scan_asked_during_the_hold_does_not_move_the_head(body):
    manager, send = body
    aim(manager, send)
    pause(4.0)
    send({"command": "hearing"}, {"command": "scan", "yaw": 60.0, "explicit": True})
    pause(3.0)
    assert yaws(manager) == [-60.0]


def test_the_outside_follow_does_not_abandon_the_aim(body):
    manager, send = body
    aim(manager, send)
    pause(5.0)                              # the head never got there
    assert yaws(manager) == [-60.0]


def test_a_face_in_view_and_a_cue_do_not_take_the_head_from_the_aim(body, monkeypatch):
    manager, send = body
    tick = [0]

    def face(opener=None):
        tick[0] += 1                                    # moves a hair, so it reads as live
        return (0.6, 0.001 * (tick[0] % 5))

    aim(manager, send)
    monkeypatch.setattr(home_body, "face_target", face)
    send({"command": "cue", "cue": "offer", "bearing_rad": 0.8}, {"command": "look_up"})
    pause(5.0)
    assert yaws(manager) == [-60.0]


def test_the_done_aim_gives_the_head_back_to_the_voice(body):
    manager, send = body
    aim(manager, send)
    send({"command": "aim", "aim_id": "a1-done", "hold_s": 0.0})
    pause(1.5)
    send({"command": "turn_to", "yaw": 45.0, "clear": True})
    assert wait_for(lambda: 45.0 in yaws(manager), 10.0), yaws(manager)


def test_the_hold_ending_gives_the_head_back_to_the_voice(body):
    manager, send = body
    aim(manager, send, hold_s=1.0)
    pause(6.0)
    send({"command": "turn_to", "yaw": 45.0, "clear": True})
    assert wait_for(lambda: 45.0 in yaws(manager), 10.0), yaws(manager)


def test_an_aim_does_not_wait_for_the_voice_turn_already_under_way(body):
    manager, send = body
    send({"command": "turn_to", "yaw": 60.0, "clear": True})
    assert wait_for(lambda: 60.0 in yaws(manager), 10.0), yaws(manager)
    send({**AIM, "yaw_deg": -30.0})
    assert wait_for(lambda: -30.0 in yaws(manager), 0.6), yaws(manager)
