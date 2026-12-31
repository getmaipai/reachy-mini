"""Muted from MaiPai Home: the robot rests with its head down, opens no microphone or camera, and an unreadable state stays muted."""
import json

import pytest

import agent_service

KEY = "robot.muted"


class FakeHome:
    def __init__(self):
        self.active, self.trying, self.said = False, False, []

    def wake(self, *args):
        self.active = True
        self.said.append("wake")

    def sleep(self):
        self.active = self.trying = False
        self.said.append("sleep")

    def mic(self):
        self.said.append("mic")

    def features(self, update):
        self.said.append(("features", update))


@pytest.fixture
def posts(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(agent_service, "KIT", str(tmp_path))
    monkeypatch.setattr(agent_service, "post", lambda path, *a, **k: seen.append(path))
    monkeypatch.setattr(agent_service, "get_json", lambda *a, **k: {})
    monkeypatch.setattr(agent_service, "log", lambda message: None)
    monkeypatch.setattr(agent_service.time, "sleep", lambda s: None)
    monkeypatch.setattr(agent_service.sleep_sound, "go_to_sleep", lambda post, *a: post("/api/move/play/goto_sleep"))
    return seen


def robot(monkeypatch):
    comp = agent_service.Companion()
    comp.home = FakeHome()
    comp.booted = False
    comp.last_asleep = False
    comp.power_check_at = float("inf")
    comp.stops = []
    monkeypatch.setattr(comp, "_run", lambda fn, *args: fn(*args))
    monkeypatch.setattr(comp, "_app_state", lambda: None)
    monkeypatch.setattr(comp, "stop_listener", lambda: comp.stops.append("stop"))
    monkeypatch.setattr(comp, "return_mic", lambda: None)
    return comp


def told(comp, value):
    comp.home_command("settings_changed", {"values": {KEY: value}})


def test_plan_p31_muted_lies_down_and_ends_the_conversation(monkeypatch, posts):
    comp = robot(monkeypatch)
    comp.home.active = True
    told(comp, True)
    comp.muted_at = -1000.0            # the reply that said "muted" has long finished
    comp.tick(1000.0, False, True, True)
    assert "sleep" in comp.home.said and "/api/move/play/goto_sleep" in posts
    assert comp.home.active is False


def test_plan_p31_a_muted_robot_never_opens_the_microphone(monkeypatch, posts):
    comp = robot(monkeypatch)
    told(comp, True)
    opened = []
    monkeypatch.setattr(agent_service.subprocess, "Popen", lambda *a, **k: opened.append(a))
    comp.tick(1000.0, True, True, True)
    comp.start_listener()
    for why in ("wake word", "antenna touch", "offer", "look", "question asked"):
        comp._wake_home(why)
    comp._wake_and_chat("boot")
    comp.wake_q.put("WAKE 0.9")
    comp.tick(1001.0, True, True, True)
    assert opened == [] and "wake" not in comp.home.said and comp.wake_q.empty()
    assert not any("wake_up" in path for path in posts)


def test_plan_p31_mute_survives_a_restart(monkeypatch, posts):
    told(robot(monkeypatch), True)
    again = robot(monkeypatch)
    again._wake_home("wake word")
    assert again.home.said == []


@pytest.mark.parametrize("stored", ["{nonsense", "[]", json.dumps({KEY: "maybe"}), json.dumps({KEY: None})])
def test_plan_p31_an_unreadable_state_stays_muted(monkeypatch, posts, tmp_path, stored):
    (tmp_path / "posture.json").write_text(stored)
    comp = robot(monkeypatch)
    comp._wake_home("wake word")
    assert comp.home.said == []


def test_plan_p31_an_older_home_changes_nothing_and_unmute_wakes_again(monkeypatch, posts):
    comp = robot(monkeypatch)
    comp.home_command("settings_changed", {"values": {"robot.gaze_interest": False}})
    assert comp.posture.muted is False
    told(comp, True)
    told(comp, False)
    comp._wake_home("wake word")
    assert "wake" in comp.home.said


def test_plan_p31_muted_still_says_an_urgent_line_without_waking(monkeypatch, posts):
    comp = robot(monkeypatch)
    told(comp, True)
    monkeypatch.setitem(agent_service.AGENT_STATE, "asleep", True)
    spoken = []
    assert comp.speak_awake(lambda: spoken.append(1) or True) == "said"
    assert spoken == [1] and "wake" not in comp.home.said
    assert comp.asked_aloud("Are you there?") is False
