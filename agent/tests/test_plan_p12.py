"""Home's silent "go on" cue at an unfinished pause: declared in the hello, sent to the body helper, performed as a small nod."""
import asyncio
import json
import sys
import time

import home_client
import home_gestures
import thermal_shed

from test_home_cue_wiring import listen, start, wait_for
from test_voice_shared_client import Socket, _voice


def test_plan_p12_a_session_hello_declares_go_on_cue(monkeypatch):
    ran = {}
    monkeypatch.setattr(home_client.care_mood_unit, "DEFAULT", __import__("types").SimpleNamespace(care=lambda _why: None))

    class Client:
        cookie = "session=abc"
        socket = Socket([])

        async def run(self, mic, handler, player, *, hello=None, on_open=None, on_first_block=None, tasks=()):
            ran["hello"] = hello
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
    assert "go_on_cue" in ran["hello"]["capabilities"]


def test_plan_p12_the_cue_reaches_the_body_helper():
    _, lines = listen([{"type": "cue", "cue": "go_on"}])
    assert lines == [{"command": "cue", "cue": "go_on"}]


def test_plan_p12_the_body_nods_and_stays_facing_the_person(monkeypatch, capsys):
    manager, stdin = start(monkeypatch)
    stdin.lines.append(json.dumps({"command": "cue", "cue": "go_on"}))
    assert wait_for(lambda: any(m.target_head_pose[4] == home_gestures.NOD_DOWN_DEG for m in manager.moves), 3.0)
    assert all(m.target_head_pose[5] == 0.0 for m in manager.moves)


def test_plan_p12_no_nod_while_too_warm(monkeypatch, capsys):
    monkeypatch.setattr(type(thermal_shed.SHED), "gestures_suspended", property(lambda self: True))
    manager, stdin = start(monkeypatch)
    stdin.lines.append(json.dumps({"command": "cue", "cue": "go_on"}))
    time.sleep(0.5)
    assert manager.moves == []
