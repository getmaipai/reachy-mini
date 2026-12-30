"""A look up that finds nobody comes back down. On the robot it stayed aimed at the ceiling, with the camera reporting no face."""
import json
import sys
import threading

import home_body
from test_home_cue_wiring import start, wait_for


def pitches(manager):
    return [move.target_head_pose[4] for move in manager.moves if move.duration != float("inf")]


def test_a_look_up_that_finds_nobody_returns_to_level(monkeypatch):
    monkeypatch.setattr(home_body, "MOVE_SETTLE_S", 0.1)
    monkeypatch.setattr(home_body, "LOOK_UP_RETURN_S", 0.5)
    monkeypatch.setattr(home_body, "face_target", lambda opener=None: None)
    manager, stdin = start(monkeypatch)
    stdin.lines.append(json.dumps({"command": "look_up"}))
    assert wait_for(lambda: -20.0 in pitches(manager), 10.0), pitches(manager)
    assert wait_for(lambda: pitches(manager)[-1] == home_body.HOME_PITCH_DEG, 20.0), pitches(manager)


def test_a_look_up_that_finds_a_face_stays(monkeypatch):
    monkeypatch.setattr(home_body, "MOVE_SETTLE_S", 0.1)
    monkeypatch.setattr(home_body, "LOOK_UP_RETURN_S", 1.0)
    seen, tick = [False], [0]

    def face(opener=None):
        if not seen[0]:
            return None
        tick[0] += 1                                    # moves a hair, so it reads as live
        return (0.0, 0.001 * (tick[0] % 5))

    monkeypatch.setattr(home_body, "face_target", face)
    manager, stdin = start(monkeypatch)
    stdin.lines.append(json.dumps({"command": "look_up"}))
    assert wait_for(lambda: -20.0 in pitches(manager), 10.0), pitches(manager)
    seen[0] = True                                      # somebody is there once the head is up
    threading.Event().wait(4.0)
    assert home_body.HOME_PITCH_DEG not in pitches(manager), pitches(manager)
