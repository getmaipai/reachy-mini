"""The daemon's face tracker never outlives the camera it reads: left running over a released camera it spins one core."""
import sys

import agent_service
from test_turn_to import FakeRobot, run_main


def test_the_tracker_is_off_before_the_camera_is_released(monkeypatch):
    sent = []
    monkeypatch.setattr(agent_service, "post", lambda path, *a, **k: sent.append(path))
    monkeypatch.setattr(agent_service.time, "sleep", lambda _s: None)
    fake = type("Companion", (), {})()
    assert agent_service.Companion.borrow_mic(fake) is True
    assert sent == ["/api/media/tracking/disable", "/api/media/release"]


def test_a_refused_tracker_call_still_releases_the_microphone(monkeypatch):
    sent = []

    def post(path, *a, **k):
        sent.append(path)
        if path == "/api/media/tracking/disable":
            raise OSError("Backend not running")

    monkeypatch.setattr(agent_service, "post", post)
    monkeypatch.setattr(agent_service.time, "sleep", lambda _s: None)
    fake = type("Companion", (), {})()
    assert agent_service.Companion.borrow_mic(fake) is True
    assert sent[-1] == "/api/media/release" and fake.mic_borrowed


def test_the_body_helper_stops_the_tracker_when_it_ends(monkeypatch):
    holder = {}
    thread = run_main(monkeypatch, [], holder)
    thread.join(timeout=30)
    assert not thread.is_alive()
    assert holder["manager"].robot.weights[-1] == "off"
