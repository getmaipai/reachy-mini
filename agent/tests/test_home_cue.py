"""Home brain option: no connecting cue while Home gets ready, and one soft chime when it hears you."""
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


def companion(monkeypatch, events, home=True):
    service = agent_service.Companion.__new__(agent_service.Companion)
    service.app = "conversation"
    service.app_running = False
    service.last_talk = 0
    service.cooldown = 0
    service.home = FakeHome() if home else None
    monkeypatch.setattr(agent_service, "log", lambda message: events.append(("log", message)))
    monkeypatch.setattr(service, "stop_listener", lambda: events.append(("stop_listener", None)))
    monkeypatch.setattr(service, "return_mic", lambda: events.append(("return_mic", None)))
    monkeypatch.setattr(service, "_app_state", lambda: None)
    monkeypatch.setattr(agent_service, "post", lambda path, *a, **k: events.append(("post", path)))
    monkeypatch.setattr(agent_service, "set_volume_now", lambda: events.append(("volume", None)))
    monkeypatch.setattr(agent_service, "set_volume_later", lambda *a: events.append(("volume_later", None)))
    monkeypatch.setattr(agent_service.time, "sleep", lambda s: None)
    return service


def fresh_cue(monkeypatch):
    """A Cue of its own, so a pulse left over from another test cannot leak in."""
    cue = agent_service.Cue()
    monkeypatch.setattr(agent_service, "CUE", cue)
    return cue


def test_the_home_wake_starts_no_connecting_cue(monkeypatch):
    events = []
    service = companion(monkeypatch, events)
    cue = fresh_cue(monkeypatch)
    assert service.cue_begin() is False
    assert cue.until == 0.0                              # no 45 s eye pulse either
    assert cue.thread is None                            # and no getting-ready loop


def test_the_antenna_and_appstart_events_start_no_connecting_cue_in_home_mode(monkeypatch):
    events = []
    service = companion(monkeypatch, events)
    cue = fresh_cue(monkeypatch)
    service.antenna_at = 0.0
    for _kind in ("antenna", "appstart"):
        assert service.cue_begin() is False
    assert cue.until == 0.0
    assert cue.thread is None


def test_stock_wakes_still_start_the_connecting_cue(monkeypatch):
    events = []
    service = companion(monkeypatch, events, home=False)
    cue = fresh_cue(monkeypatch)
    assert service.cue_begin() is True
    import time
    assert cue.connecting(time.monotonic()) is True           # the eyes pulse while the app starts
    cue.stop.set()
    if cue.thread:
        cue.thread.join(3)                               # the getting-ready loop is done before the next test


def test_the_home_chime_plays_ready_once_and_clears_the_pulse(monkeypatch):
    sounds = []
    monkeypatch.setattr(agent_service, "play", lambda name: sounds.append(name))
    monkeypatch.setattr(agent_service, "SOFT_WAKE", 1)
    cue = agent_service.Cue()
    monkeypatch.setattr(agent_service, "CUE", cue)
    cue.until = 1234.5
    service = companion(monkeypatch, [], home=True)
    assert service.home_hearing() is True
    assert sounds == ["ready.wav"]
    assert cue.until == 0.0


def test_the_soft_setting_off_silences_the_home_chime(monkeypatch):
    sounds = []
    monkeypatch.setattr(agent_service, "play", lambda name: sounds.append(name))
    monkeypatch.setattr(agent_service, "SOFT_WAKE", 0)
    monkeypatch.setattr(agent_service, "CUE", agent_service.Cue())
    service = companion(monkeypatch, [], home=True)
    assert service.home_hearing() is False
    assert sounds == []


def test_a_home_wake_chimes_when_hearing_arrives_and_not_before(monkeypatch):
    """The microphone opens about 0.3 s after the wake; the chime belongs to HEARING, not to the wake."""
    events = []
    sounds = []
    monkeypatch.setattr(agent_service, "play", lambda name: sounds.append(name))
    monkeypatch.setattr(agent_service, "SOFT_WAKE", 1)
    monkeypatch.setattr(agent_service, "CUE", agent_service.Cue())
    service = companion(monkeypatch, events)
    service._wake_and_chat("wake word")
    assert sounds == []                                  # the wake itself is silent
    service.home_hearing()
    assert sounds == ["ready.wav"]