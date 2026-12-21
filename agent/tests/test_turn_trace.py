"""ROBOT-TRACE-01: the robot reports its own stages only while Home's turn trace is on, and keeps no words while it is off."""
import asyncio
import json

import agent_service
import home_client


class Socket:
    def __init__(self, items=()):
        self.items, self.sent = list(items), []

    def __aiter__(self):
        return self._feed()

    async def _feed(self):
        for item in self.items:
            yield json.dumps(item) if isinstance(item, dict) else item

    async def send(self, text):
        self.sent.append(json.loads(text))


def listen(items):
    voice, socket = home_client.HomeVoice(), Socket(items)
    voice.body.command = lambda *a, **k: True
    voice.body.cue = lambda *a, **k: None
    voice.body.flush = voice.body.state = lambda *a, **k: None
    player = home_client.Player()
    asyncio.run(voice._listen(socket, player, home_client.IdleClock(0)))
    return voice, socket, player


def traced(socket):
    return [(m["stage"], m.get("reason")) for m in socket.sent if m.get("type") == "trace"]


AUDIO = {"type": "audio", "generation": 1}
ON = {"type": "trace", "on": True, "id": "tr-abc123"}


def test_off_the_robot_sends_nothing():
    voice, socket, _ = listen([AUDIO, {"type": "cue", "cue": "notice"}, {"type": "state", "value": "listening"}])
    asyncio.run(voice._trace_play(socket, home_client.Player()))
    assert socket.sent == []


def test_on_it_reports_received_and_what_the_body_did():
    _, socket, _ = listen([ON, AUDIO, {"type": "cue", "cue": "notice"}])
    assert traced(socket) == [("robot_received", None), ("robot_action", "notice")]
    assert all(m["id"] == "tr-abc123" for m in socket.sent)


def test_on_it_reports_play_started_then_finished_once():
    voice, socket, player = listen([ON, AUDIO])
    player.written, player.ends_at = 1600, player.clock() - 1.0
    asyncio.run(voice._trace_play(socket, player))
    asyncio.run(voice._trace_play(socket, player))
    assert traced(socket)[1:] == [("robot_play_started", None)]
    voice.reply_all_sent = True
    asyncio.run(voice._trace_play(socket, player))
    asyncio.run(voice._trace_play(socket, player))
    assert traced(socket)[1:] == [("robot_play_started", None), ("robot_play_finished", None)]


def test_a_cut_reply_never_reports_finished():
    voice, socket, player = listen([ON, AUDIO, {"type": "flush"}])
    voice.reply_all_sent = True
    asyncio.run(voice._trace_play(socket, player))
    assert traced(socket) == [("robot_received", None)]


def test_switched_off_the_robot_stops_reporting():
    _, socket, _ = listen([ON, {"type": "trace", "on": False}, AUDIO])
    assert socket.sent == []


def test_words_are_kept_only_while_tracing(tmp_path):
    path = tmp_path / "turns.log"
    agent_service.record_turn("USER", "what time is it", True, path=str(path))
    assert "what time is it" in path.read_text()
    agent_service.record_turn("USER", "another line", False, path=str(path))
    assert not path.exists()


def test_the_robot_keeps_words_only_when_home_says_so(monkeypatch):
    said = []
    monkeypatch.setattr(home_client, "emit", said.append)
    listen([ON, {**ON, "words": True}, {**ON, "words": "yes"}, {"type": "trace", "on": False}])
    assert [s for s in said if s.startswith("TRACE")] == ["TRACE on", "TRACE on words", "TRACE on", "TRACE off"]
