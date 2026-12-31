"""How much the robot moves on its own (still, calm, lively), as set in MaiPai Home and kept across a restart."""
import json
import math
import random
import sys
import types

import numpy as np
import pytest

import home_body
import home_client
import posture

from test_home_cue_wiring import start, wait_for
from test_plan_p31 import posts, robot   # noqa: F401  (posts is a fixture)
from test_turn_to import FakeProc

KEY = "robot.liveliness"


def motion(level, monkeypatch, seconds=300.0):
    """(head yaw, head pitch, right antenna, lift) over some minutes of the real idle move at this level."""
    monkeypatch.setattr(home_body, "_liveliness", level)
    home_body.note_presence()
    monkeypatch.setattr(home_body, "tiredness", lambda: 0.0)
    random.seed(1)

    class Move:
        def __init__(self, **kwargs):
            pass

    idle = home_body.idle_at(Move, lambda x, y, z, r, p, yaw, degrees: (x, y, z, r, p, yaw), 0.0, 0.0)()
    samples = []
    for step in range(int(seconds / 0.05)):
        pose, antennas, _body = idle.evaluate(step * 0.05)
        samples.append((pose[5], pose[4], float(antennas[0]), pose[2]))
    return np.array(samples)


def busy_seconds(samples):
    return float(np.count_nonzero(np.abs(samples[:, 0]) > 0.05)) * 0.05


def test_plan_p60_still_has_no_glances_and_no_swaying_but_breathes(monkeypatch):
    still = motion("still", monkeypatch)
    assert np.abs(still[:, 0]).max() == 0 and np.abs(still[:, 1]).max() == 0
    assert np.ptp(still[100:, 2]) == 0
    assert np.ptp(still[:, 3]) > 0            # it still breathes


def test_plan_p60_lively_moves_wider_and_twice_as_often_than_calm(monkeypatch):
    calm, lively = motion("calm", monkeypatch), motion("lively", monkeypatch)
    assert np.abs(lively[:, 0]).max() > 1.3 * np.abs(calm[:, 0]).max()
    assert busy_seconds(lively) > 1.5 * busy_seconds(calm)
    assert np.ptp(lively[100:, 2]) > 1.3 * np.ptp(calm[100:, 2])
    assert np.abs(lively[:, 0]).max() < 6 and np.abs(lively[:, 1]).max() < home_body.TIRED_DROOP_DEG


def test_plan_p60_still_starts_no_look_about(monkeypatch):
    monkeypatch.setattr(home_body, "_liveliness", "still")
    nothing = types.SimpleNamespace(active=lambda: False, holding=lambda now: False)
    assert home_body.idle_gaze_step(None, nothing, nothing, (0.0, 0.0), 0.0, False) is False


def test_plan_p60_the_setting_reaches_the_running_body_helper(monkeypatch, posts):   # noqa: F811
    comp = robot(monkeypatch)
    voice = home_client.HomeVoice()
    voice.body = home_client.BodyFeatures(enabled=True)
    voice.body.proc = FakeProc()
    comp.home.features = lambda update: home_client.apply_features(voice.body, json.loads(json.dumps(update)))
    comp.home_command("settings_changed", {"values": {KEY: "still"}})
    assert [json.loads(line) for line in voice.body.lines.queue] == [{"command": "liveliness", "level": "still"}]


def test_plan_p60_the_helper_applies_the_command(monkeypatch):
    monkeypatch.setattr(home_body, "_liveliness", "calm")
    _manager, stdin = start(monkeypatch)
    stdin.lines.append(json.dumps({"command": "liveliness", "level": "lively"}))
    assert wait_for(lambda: home_body._liveliness == "lively", 3.0)


def test_plan_p60_a_restart_keeps_it_and_an_older_home_stays_calm(monkeypatch, posts, tmp_path):   # noqa: F811
    assert robot(monkeypatch).posture.liveliness == "calm"
    robot(monkeypatch).home_command("settings_changed", {"values": {KEY: "still"}})
    assert robot(monkeypatch).posture.liveliness == "still"
    monkeypatch.setattr(home_body, "POSTURE_PATH", str(tmp_path / posture.FILE))
    monkeypatch.setattr(home_body, "_liveliness", "calm")
    start(monkeypatch)
    assert wait_for(lambda: home_body._liveliness == "still", 3.0)
    robot(monkeypatch).home_command("settings_changed", {"values": {KEY: "bouncy"}})
    assert robot(monkeypatch).posture.liveliness == "calm"


def test_plan_p60_still_does_not_sway_while_resting(monkeypatch, posts):   # noqa: F811
    comp = robot(monkeypatch)
    comp.home_command("settings_changed", {"values": {KEY: "still"}})
    comp.sway, moved = [0.0, 0.0, 1], []
    comp.head = types.SimpleNamespace(run=lambda *a: moved.append(a))
    comp._sway()
    assert moved == []
