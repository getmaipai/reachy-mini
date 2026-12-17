"""Wake motors are enabled before the slower conversation app startup."""
import agent_service


def test_wake_enables_motors_before_starting_app(monkeypatch):
    events = []
    service = agent_service.Companion.__new__(agent_service.Companion)
    service.app = "conversation"
    service.app_running = False
    service.last_talk = 0

    monkeypatch.setattr(agent_service, "log", lambda message: events.append(("log", message)))
    monkeypatch.setattr(service, "stop_listener", lambda: events.append(("stop_listener", None)))
    monkeypatch.setattr(service, "return_mic", lambda: events.append(("return_mic", None)))
    monkeypatch.setattr(service, "_app_state", lambda: None)
    monkeypatch.setattr(agent_service, "post", lambda path: events.append(("post", path)))
    monkeypatch.setattr(agent_service, "set_volume_now", lambda: events.append(("volume", None)))
    monkeypatch.setattr(agent_service, "set_volume_later", lambda: events.append(("volume_later", None)))
    monkeypatch.setattr(agent_service.CUE, "begin", lambda: events.append(("cue", None)))

    service._wake_and_chat("test")

    motors = events.index(("post", "/api/motors/set_mode/enabled"))
    app = events.index(("post", "/api/apps/start-app/conversation"))
    assert motors < app


def test_wake_starts_the_head_lift_before_the_app(monkeypatch):
    """The chat app blocks about 2 s on its own wake move when it finds the sleep pose.
    The kit starts the move first, once the daemon has the sound card back, so the app skips it."""
    events = []
    service = agent_service.Companion.__new__(agent_service.Companion)
    service.app = "conversation"
    service.app_running = False
    service.last_talk = 0

    monkeypatch.setattr(agent_service, "log", lambda message: events.append(("log", message)))
    monkeypatch.setattr(service, "stop_listener", lambda: events.append(("stop_listener", None)))
    monkeypatch.setattr(service, "return_mic", lambda: events.append(("return_mic", None)))
    monkeypatch.setattr(service, "_app_state", lambda: None)
    monkeypatch.setattr(agent_service, "post", lambda path: events.append(("post", path)))
    monkeypatch.setattr(agent_service, "set_volume_now", lambda: events.append(("volume", None)))
    monkeypatch.setattr(agent_service, "set_volume_later", lambda: events.append(("volume_later", None)))
    monkeypatch.setattr(agent_service.CUE, "begin", lambda: events.append(("cue", None)))

    service._wake_and_chat("test")

    move = events.index(("post", "/api/move/play/wake_up"))
    assert events.index(("return_mic", None)) < move < events.index(("post", "/api/apps/start-app/conversation"))


def test_wake_still_starts_the_app_when_the_head_lift_fails(monkeypatch):
    events = []
    service = agent_service.Companion.__new__(agent_service.Companion)
    service.app = "conversation"
    service.app_running = False
    service.last_talk = 0

    def post(path):
        if path == "/api/move/play/wake_up":
            raise OSError("daemon busy")
        events.append(path)

    monkeypatch.setattr(agent_service, "log", lambda message: events.append(message))
    monkeypatch.setattr(service, "stop_listener", lambda: None)
    monkeypatch.setattr(service, "return_mic", lambda: None)
    monkeypatch.setattr(service, "_app_state", lambda: None)
    monkeypatch.setattr(agent_service, "post", post)
    monkeypatch.setattr(agent_service, "set_volume_now", lambda: None)
    monkeypatch.setattr(agent_service, "set_volume_later", lambda: None)
    monkeypatch.setattr(agent_service.CUE, "begin", lambda: None)

    service._wake_and_chat("test")

    assert "/api/apps/start-app/conversation" in events
    assert any("head lift" in str(e) for e in events)
