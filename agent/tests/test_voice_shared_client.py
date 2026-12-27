"""The voice session runs on the shared duplex client (maipai_bot_host.speech.duplex.DuplexClient): no second socket loop here."""
import asyncio
import json
import sys
import types

import pytest
import home_client
from maipai_bot_host.speech import duplex


def test_the_agent_keeps_no_socket_loop_of_its_own():
    for gone in ("connect", "_send", "_report"):
        assert gone not in vars(home_client.HomeVoice), f"HomeVoice.{gone} is a second copy of the shared client"
    assert home_client.DuplexClient is duplex.DuplexClient
    source = open(home_client.__file__).read()
    assert "websockets" not in source.split("class HomeVoice")[1], "the socket is opened by the shared client only"


class Socket:
    def __init__(self, messages):
        self.messages, self.sent = list(messages), []

    async def send(self, message):
        self.sent.append(message)

    def __aiter__(self):
        return self

    async def __anext__(self):
        if not self.messages:
            raise StopAsyncIteration
        return self.messages.pop(0)


class Body:
    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        if name in ("listen_pose", "take_stare", "voice_guard"):
            raise AttributeError(name)
        return lambda *a, **k: self.calls.append(name)

    async def face_wake_voice(self):
        self.calls.append("face_wake_voice")

    def listen_pose(self, on, why):
        self.calls.append(("listen_pose", on, why))


def _voice():
    voice = home_client.HomeVoice.__new__(home_client.HomeVoice)
    voice.sleep_requested, voice.sleep_reason = asyncio.Event(), "quiet"
    voice.body = Body()
    voice.clip = types.SimpleNamespace(ask=lambda payload: False, reset=lambda: None, block=lambda block: None)
    return voice


def listen(voice, messages, player=None):
    socket = Socket(json.dumps(m) if isinstance(m, dict) else m for m in messages)
    idle = home_client.IdleClock(60.0)
    asyncio.run(voice._listen(socket, player or home_client.Player(), idle))
    return socket


def test_homes_messages_reach_the_body_through_the_shared_loop(capsys, monkeypatch):
    monkeypatch.setattr(duplex, "PLAYOUT_DRAIN_S", 0.0)
    voice = _voice()
    player = home_client.Player()
    listen(voice, [{"type": "audio", "generation": 4}, b"\x00\x00" * 160, {"type": "state", "value": "speaking"},
                   {"type": "transcript", "role": "assistant", "text": "hello   there", "final": True},
                   {"type": "look"}, {"type": "cue", "cue": "notice", "bearing_rad": 0.2}, {"type": "flush", "fade_ms": 50},
                   {"type": "trace", "on": True, "id": "t1", "words": True}], player)
    assert not voice.sleep_requested.is_set()
    listen(voice, [{"type": "command", "name": "sleep"}])          # nothing left to play: Home's sleep ends the session
    out = capsys.readouterr().out
    assert player.generation == 4 and "STATE speaking" in out and "ASSISTANT hello there" in out and "TRACE on words" in out
    assert [c for c in voice.body.calls if c in ("state", "look_now", "cue", "flush")] == ["state", "look_now", "cue", "flush"]
    assert voice.sleep_requested.is_set() and voice.sleep_reason == "" and voice.trace_id == "t1"


def test_a_soft_wake_is_taken_up_or_dropped_by_what_home_sends(capsys):
    for message, engaged in (({"type": "audio", "generation": 1}, True), ({"type": "state", "value": "thinking"}, True),
                             ({"type": "cue", "cue": "offer"}, True), ({"type": "cue", "cue": "relax"}, False)):
        voice = _voice()
        voice.begin_soft()
        listen(voice, [message])
        assert voice.engagement is None
        assert ("ENGAGED" in capsys.readouterr().out) is engaged
        assert voice.sleep_requested.is_set() is (not engaged)
        if not engaged:
            assert voice.sleep_reason == "soft_drop"


def test_a_session_says_who_woke_it_counts_as_care_and_ends_on_homes_sleep(monkeypatch, capsys):
    cared, ran = [], {}
    monkeypatch.setattr(home_client.care_mood_unit, "DEFAULT", types.SimpleNamespace(care=cared.append))

    class Client:
        cookie = "session=abc"
        socket = Socket([])

        async def run(self, mic, handler, player, *, hello=None, on_open=None, on_first_block=None, tasks=()):
            ran.update(hello=hello, tasks=len(tasks), handler=handler)
            await on_open()
            return "sleep"

    voice = _voice()
    voice.base, voice.cookie, voice.woke, voice.idle_seconds = "http://192.0.2.20:8787", None, "wake_word", 60.0
    voice.session_running = False
    voice.capture_cmd = [sys.executable, "-c", "import time; time.sleep(5)"]
    voice.playback_cmd = [sys.executable, "-c", "import sys; sys.stdin.read()"]
    voice.paired = lambda: True
    voice.check_in_soon = lambda: None
    voice.duplex_client = lambda: Client()

    async def no_overheard(socket):
        return None

    voice.send_overheard = no_overheard
    monkeypatch.setattr(home_client.HomeVoice, "_play", lambda self, player, playback, stop, body: None)
    asyncio.run(voice.session(0.0))
    assert ran["hello"]["woke"] == "wake_word"
    assert ran["hello"]["geometry"] == {
        "hfov_deg": 75.0, "vfov_deg": 44.0, "yaw_min_deg": -170.0, "yaw_max_deg": 170.0,
        "pitch_min_deg": -30.0, "pitch_max_deg": 25.0,
    }
    assert ran["tasks"] >= 4 and isinstance(ran["handler"], duplex.DuplexHandler)
    assert cared == ["talk"] and voice.cookie == "session=abc"
    assert voice.sleep_requested.is_set() and voice.sleep_reason == "" and voice.session_running is False
    assert "start" in voice.body.calls and "face_wake_voice" in voice.body.calls and "sleep" in voice.body.calls
    assert voice.body.calls.index(next(c for c in voice.body.calls if isinstance(c, tuple) and c[0] == "listen_pose")) < voice.body.calls.index("face_wake_voice")


@pytest.mark.parametrize("woke,expected", [("wake_word", True), ("antenna", True), ("stare", True), ("soft_word", False), (None, False)])
def test_open_pose_only_acknowledges_a_person_wake_and_precedes_face_read(monkeypatch, woke, expected):
    class Client:
        cookie = "session=abc"
        socket = Socket([])

        async def run(self, mic, handler, player, *, hello=None, on_open=None, on_first_block=None, tasks=()):
            await on_open()
            return "sleep"

    voice = _voice()
    voice.base, voice.cookie, voice.woke, voice.idle_seconds = "http://192.0.2.20:8787", None, woke, 60.0
    voice.session_running = False
    voice.capture_cmd = [sys.executable, "-c", "import time; time.sleep(0.05)"]
    voice.playback_cmd = [sys.executable, "-c", "import sys; sys.stdin.read()"]
    voice.paired = lambda: True
    voice.check_in_soon = lambda: None
    voice.duplex_client = lambda: Client()
    async def no_overheard(socket): return None
    voice.send_overheard = no_overheard
    monkeypatch.setattr(home_client.HomeVoice, "_play", lambda self, player, playback, stop, body: None)
    asyncio.run(voice.session(0.0))
    pose_indexes = [i for i, c in enumerate(voice.body.calls) if isinstance(c, tuple) and c[0] == "listen_pose"]
    assert bool(pose_indexes) is expected
    if expected:
        assert pose_indexes[0] < voice.body.calls.index("face_wake_voice")
