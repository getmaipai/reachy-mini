"""Overheard words that were not for the robot must leave it resting, as it was: a dropped quiet wake used to forget the rest, so the
motion watch took the resting robot for a frozen one and reopened the conversation with no wake word."""

import pytest

import agent_service
import body_features
from test_home_mode import companion

POSE = {"head_pose": {"roll": 0.0, "pitch": 0.0, "yaw": 0.0, "z": 0.0}, "antennas_position": [0.0, 0.0]}


@pytest.fixture
def resting(monkeypatch):
    events = []
    service = companion(monkeypatch, events)
    monkeypatch.setattr(body_features.BodyFeatures, "stare", (True, "medium"))
    monkeypatch.setattr(body_features.BodyFeatures, "camera_off", False)
    for name in ("start_watcher", "stop_watcher", "_camera_back"):
        monkeypatch.setattr(service, name, lambda: None)
    monkeypatch.setattr(service, "_run", lambda fn, *a: fn(*a))
    service.stillness, service.stuck, service.moves = agent_service.Stillness(), 0, 0
    service.home.wake = lambda *a: setattr(service.home, "active", True)
    service.busy = None
    service.home.active = True
    service._quiet("no one talked")
    assert service.resting is not None
    return service, events


def overhear_and_drop(service):
    service._wake_home("soft word")
    assert service.resting is None and service.home.active
    service.soft_dropped()


def test_a_dropped_quiet_wake_goes_back_to_rest_and_is_not_restarted(resting):
    service, events = resting
    began = service.resting
    for _ in range(3):
        overhear_and_drop(service)
        start = service.cooldown + 1
        for second in range(15):
            service.watch_motion(start + second, POSE, False)
    said = [text for kind, text in events if kind == "log"]
    assert not [text for text in said if "not moving" in text]
    assert not service.home.active
    assert service.resting == began            # the rest keeps its own limit: a talking room does not stretch it


def test_the_rest_still_ends_in_sleep_at_its_limit_after_a_drop(resting):
    service, events = resting
    began = service.resting
    overhear_and_drop(service)
    service.rest_tick(began + agent_service.STARE_REST_MIN * 60 + 1, False)
    assert service.resting is None and ("post", "/api/move/play/goto_sleep") in events


def test_a_drop_with_no_rest_before_it_starts_none(resting):
    service, _ = resting
    service._end_rest()
    overhear_and_drop(service)
    assert service.resting is None


def test_a_real_wake_after_a_quiet_one_forgets_the_rest(resting):
    service, _ = resting
    service._wake_home("soft word")
    service.soft_engaged()
    service.home.active = False
    service._wake_home("wake word")
    service.soft_dropped()
    assert service.resting is None
