"""HUM-95: with robot.gaze_interest on, the old kit never starts its random look about or look back to where a face was."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import agent_service  # noqa: E402
import gaze as gaze_mod  # noqa: E402
import home_body  # noqa: E402
import home_client  # noqa: E402


class Cues:
    def __init__(self):
        self.started = []

    def active(self):
        return False

    def start(self, *args, **kwargs):
        self.started.append(args)
        return None


class Hold:
    def holding(self, now):
        return False


def _due_gaze():
    import random

    g = gaze_mod.Gaze(rng=random.Random(1), now=0.0)
    g.next_at = 0.0
    return g


def test_idle_look_about_runs_by_default_and_not_when_interest_is_on(monkeypatch):
    monkeypatch.setattr(home_body, "room_is_empty", lambda: False)
    cues = Cues()
    assert home_body.idle_gaze_step(_due_gaze(), cues, Hold(), (0.0, 0.0), 100.0, False) is True
    cues = Cues()
    assert home_body.idle_gaze_step(_due_gaze(), cues, Hold(), (0.0, 0.0), 100.0, False, interest_on=True) is False
    assert cues.started == []


def test_body_features_tell_the_running_helper_and_remember_for_the_next_start():
    body = home_client.BodyFeatures(enabled=True)
    sent = []
    body._enqueue = sent.append

    class Alive:
        def poll(self):
            return None

    body.proc = Alive()
    body.set_gaze_interest(True)
    assert '"gaze_interest"' in sent[-1] and "true" in sent[-1]
    assert home_client.BodyFeatures.gaze_interest is True
    body.set_gaze_interest(False)
    assert "false" in sent[-1] and home_client.BodyFeatures.gaze_interest is False


def test_settings_changed_from_home_reaches_the_body():
    class Body:
        def __init__(self):
            self.calls = []

        def set_gaze_interest(self, on):
            self.calls.append(on)

    class Home:
        active = False
        body = Body()

        def features(self, update):
            home_client.apply_features(self.body, update)

    c = agent_service.Companion.__new__(agent_service.Companion)
    c.home = Home()
    c.home_command("settings_changed", {"values": {"robot.gaze_interest": True}})
    c.home_command("settings_changed", {"values": {"other": 1}})
    c.home_command("settings_changed", {"values": {"robot.gaze_interest": "yes"}})
    assert Home.body.calls == [True]
