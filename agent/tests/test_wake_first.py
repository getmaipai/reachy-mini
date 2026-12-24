"""WAKE-FIRST: the body never speaks asleep. One gate (wake_first.speak) wakes it, confirms it is awake, then speaks;
a wake that fails refuses with wake_failed; Home's announce is answered in the ack with `said` or `refused:<reason>`."""
import threading

import agent_service
import wake_first
from test_home_channel import FakeVoice, serve, wait_for
from test_home_notify import companion
import home_channel


class Body:
    def __init__(self, asleep, wakes=True):
        self.asleep, self.wakes, self.log = asleep, wakes, []

    def is_asleep(self):
        return self.asleep

    def wake(self):
        self.log.append("wake")
        if self.wakes:
            self.asleep = False

    def say(self):
        self.log.append("say" + ("-asleep" if self.asleep else ""))
        return True


def run(body, say=None, wait_s=1.0):
    now = [0.0]

    def sleep(s):
        now[0] += s
    return wake_first.speak(say or body.say, asleep=body.is_asleep, wake=body.wake, wait_s=wait_s, sleep=sleep, clock=lambda: now[0])


def test_a_sleeping_body_wakes_first_then_speaks():
    body = Body(asleep=True)
    assert run(body) == "said"
    assert body.log == ["wake", "say"]


def test_an_awake_body_just_speaks():
    body = Body(asleep=False)
    assert run(body) == "said" and body.log == ["say"]


def test_a_wake_that_fails_never_speaks_and_says_why():
    body = Body(asleep=True, wakes=False)
    assert run(body) == "refused:wake_failed"
    assert body.log == ["wake"]


def test_a_wake_that_raises_is_a_failed_wake():
    body = Body(asleep=True)
    body.wake = lambda: (_ for _ in ()).throw(RuntimeError("daemon down"))
    assert run(body) == "refused:wake_failed" and body.log == []


def test_a_busy_speaker_is_refused_busy():
    body = Body(asleep=False)
    assert run(body, say=lambda: False) == "refused:busy"


def test_the_announce_command_answers_with_said_or_refused(monkeypatch):
    c = companion()
    c.wakes = []
    state = {"asleep": True}
    monkeypatch.setitem(agent_service.AGENT_STATE, "asleep", True)
    monkeypatch.setattr(c, "_wake_and_chat", lambda why: (c.wakes.append(why), monkeypatch.setitem(agent_service.AGENT_STATE, "asleep", False)), raising=False)
    monkeypatch.setattr(agent_service.announce, "run", lambda text, urgent, **kw: True)
    assert c.home_command("announce", {"text": "Flood warning.", "urgent": True, "wake": "now"}) == {"result": "said"}
    assert c.wakes == ["announce"]
    monkeypatch.setattr(agent_service.announce, "run", lambda text, urgent, **kw: False)
    assert c.home_command("announce", {"text": "Again."}) == {"result": "refused:busy"}
    assert c.home_command("announce", {"text": "  "}) == {"result": "refused:empty"}


def test_a_body_that_cannot_wake_refuses_the_announce(monkeypatch):
    c = companion()
    monkeypatch.setitem(agent_service.AGENT_STATE, "asleep", True)
    monkeypatch.setattr(c, "_wake_and_chat", lambda why: None, raising=False)
    monkeypatch.setattr(agent_service, "WAKE_CONFIRM_S", 0.2)
    spoke = []
    monkeypatch.setattr(agent_service.announce, "run", lambda *a, **k: spoke.append(1) or True)
    assert c.home_command("announce", {"text": "Hello."}) == {"result": "refused:wake_failed"}
    assert spoke == []


def test_the_channel_puts_the_commands_answer_in_the_ack():
    got, ready = {}, threading.Event()
    serve([{"type": "device-command", "id": "1:0:ab:u", "kind": "announce", "payload": {"text": "Hi"}}], got, ready)
    assert ready.wait(5)
    channel = home_channel.HomeChannel(FakeVoice(), lambda kind, payload: {"result": "refused:wake_failed", "heard_by_someone": False, "junk": 1},
                                       url=f"ws://127.0.0.1:{got['port']}/api/devices/me/events", heartbeat_s=5)
    channel.start()
    try:
        assert wait_for(lambda: any(f.get("type") == "ack" for f in got.get("frames", [])))
        ack = [f for f in got["frames"] if f.get("type") == "ack"][0]
        assert ack == {"type": "ack", "id": "1:0:ab:u", "result": "refused:wake_failed", "heard_by_someone": False}
    finally:
        channel.stop()


def test_a_carried_or_fallen_sleeper_speaks_without_any_wake_motion():
    body = Body(asleep=True)
    now = [0.0]
    out = wake_first.speak(body.say, asleep=body.is_asleep, wake=body.wake, tucked=lambda: True, wait_s=1.0,
                           sleep=lambda s: now.__setitem__(0, now[0] + s), clock=lambda: now[0])
    assert out == "said" and body.log == ["say-asleep"]      # spoke, and wake (the head raise) was never commanded


def test_an_unreadable_carried_state_counts_as_carried():
    body = Body(asleep=True)
    out = wake_first.speak(body.say, asleep=body.is_asleep, wake=body.wake, tucked=lambda: 1 / 0)
    assert out == "said" and "wake" not in body.log


def test_the_announce_command_never_wakes_a_handled_body(monkeypatch):
    c = companion()
    monkeypatch.setattr(agent_service.Companion, "handled", True)
    monkeypatch.setitem(agent_service.AGENT_STATE, "asleep", True)
    monkeypatch.setattr(c, "_wake_and_chat", lambda why: (_ for _ in ()).throw(AssertionError("moved the head")), raising=False)
    monkeypatch.setattr(agent_service.announce, "run", lambda *a, **k: True)
    assert c.home_command("announce", {"text": "Flood warning.", "urgent": True}) == {"result": "said"}


def test_a_body_that_is_set_down_asleep_wakes_first_again(monkeypatch):
    c = companion()
    monkeypatch.setattr(agent_service.Companion, "handled", False)
    monkeypatch.setitem(agent_service.AGENT_STATE, "asleep", True)
    woke = []
    monkeypatch.setattr(c, "_wake_and_chat", lambda why: (woke.append(why), monkeypatch.setitem(agent_service.AGENT_STATE, "asleep", False)), raising=False)
    monkeypatch.setattr(agent_service.announce, "run", lambda *a, **k: True)
    assert c.home_command("announce", {"text": "Hi."}) == {"result": "said"} and woke == ["announce"]
