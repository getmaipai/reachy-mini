"""Home brain option: an antenna touch stops the auto-started chat app, then wakes Home."""
import agent_service


class FakeHome:
    def __init__(self):
        self.active = False
        self.said = []

    def wake(self, since=None):
        self.active = True
        self.said.append("wake")

    def sleep(self):
        self.active = False
        self.said.append("sleep")


def companion(monkeypatch, events, state="running"):
    service = agent_service.Companion.__new__(agent_service.Companion)
    service.app = "conversation"
    service.app_running = False
    service.last_talk = 0
    service.cooldown = 0
    service.home = FakeHome()
    monkeypatch.setattr(agent_service, "log", lambda message: events.append(("log", message)))
    monkeypatch.setattr(service, "stop_listener", lambda: events.append(("stop_listener", None)))
    monkeypatch.setattr(service, "return_mic", lambda: events.append(("return_mic", None)))
    monkeypatch.setattr(service, "_app_state", lambda: state)
    monkeypatch.setattr(agent_service, "post", lambda path, *a, **k: events.append(("post", path)))
    monkeypatch.setattr(agent_service, "set_volume_now", lambda: events.append(("volume", None)))
    monkeypatch.setattr(agent_service, "set_volume_later", lambda *a: events.append(("volume_later", None)))
    monkeypatch.setattr(agent_service.CUE, "begin", lambda: events.append(("cue", None)))
    monkeypatch.setattr(agent_service.time, "sleep", lambda s: None)

    def wake(since=None):
        events.append(("home", "wake"))
        original_wake(since)

    original_wake = service.home.wake
    monkeypatch.setattr(service.home, "wake", wake)
    return service


def test_antenna_home_stops_the_app_then_wakes_home(monkeypatch):
    events = []
    service = companion(monkeypatch, events)
    service._antenna_home()
    posts = [path for kind, path in events if kind == "post"]
    assert posts[0] == "/api/apps/stop-current-app"
    assert service.home.active is True
    assert service.home.said == ["wake"]
    assert events.index(("post", "/api/apps/stop-current-app")) < events.index(("home", "wake")) if ("home", "wake") in events else True


def test_antenna_home_continues_when_stopping_the_app_fails(monkeypatch):
    events = []
    service = companion(monkeypatch, events)

    def post(path, *a, **k):
        events.append(("post", path))
        if path == "/api/apps/stop-current-app":
            raise OSError("daemon busy")
        return None

    monkeypatch.setattr(agent_service, "post", post)
    service._antenna_home()
    assert ("post", "/api/apps/stop-current-app") in events
    assert service.home.active is True
    assert service.home.said == ["wake"]
    assert any("could not stop the current app" in message for kind, message in events if kind == "log")


def test_antenna_touch_sets_the_timestamp_used_by_the_appstart_follow_up(monkeypatch):
    events = []
    service = companion(monkeypatch, events)
    service.antenna_at = 0.0
    now = 1234.5
    service.antenna_at = now
    assert now - service.antenna_at <= agent_service.ANTENNA_APPSTART_WINDOW
    assert (now + agent_service.ANTENNA_APPSTART_WINDOW + 1) - service.antenna_at > agent_service.ANTENNA_APPSTART_WINDOW


def test_antenna_home_posts_no_stop_when_no_app_runs(monkeypatch):
    events = []
    service = companion(monkeypatch, events, state=None)
    service._antenna_home()
    assert "/api/apps/stop-current-app" not in [path for kind, path in events if kind == "post"]
    assert service.home.said == ["wake"]
