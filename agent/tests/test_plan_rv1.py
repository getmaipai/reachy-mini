"""Reply audio is buffered: the hello says so and the session's player does it."""
import asyncio
import sys
import types

import numpy as np

import home_client

from test_voice_shared_client import Socket, _voice


def test_plan_rv1_a_session_declares_and_uses_the_playout_buffer(monkeypatch):
    ran = {}
    monkeypatch.setattr(home_client.care_mood_unit, "DEFAULT", types.SimpleNamespace(care=lambda _why: None))

    class Client:
        cookie = "session=abc"
        socket = Socket([])

        async def run(self, mic, handler, player, *, hello=None, on_open=None, on_first_block=None, tasks=()):
            ran["hello"], ran["player"] = hello, player
            return "sleep"

    voice = _voice()
    voice.base, voice.cookie, voice.woke, voice.idle_seconds = "http://192.0.2.20:8787", None, "wake_word", 60.0
    voice.session_running = False
    voice.capture_cmd = [sys.executable, "-c", "import time; time.sleep(5)"]
    voice.playback_cmd = [sys.executable, "-c", "import sys; sys.stdin.read()"]
    voice.paired = lambda: True
    voice.check_in_soon = lambda: None
    voice.duplex_client = lambda: Client()
    monkeypatch.setattr(home_client.HomeVoice, "_play", lambda self, player, playback, stop, body: None)
    asyncio.run(voice.session(0.0))
    assert "playout_buffer" in ran["hello"]["capabilities"]
    player = ran["player"]
    player.start(1)
    player.push(np.zeros(1600, dtype="<i2").tobytes())      # 100 ms: held until more arrives or nothing does
    assert player.take() is None
