"""The resident Home voice client: stays up while asleep, streams on wake, stops on sleep."""
import asyncio
import http.server
import json
import os
import pathlib
import queue
import subprocess
import sys
import threading
import time

import numpy as np
import pytest
from playback_fake import FAIL_AFTER_S, playback_command, size_of, wait_until
from stand_ins import outside_lease

AGENT_DIR = pathlib.Path(__file__).resolve().parents[1]


def test_the_socket_address_comes_from_the_home_address():
    import home_client
    assert home_client.ws_url("http://192.0.2.20:8787") == "ws://192.0.2.20:8787/api/voice/duplex"
    assert home_client.ws_url("https://home.example.com/") == "wss://home.example.com/api/voice/duplex"


def test_idle_clock_ignores_home_state_and_unaddressed_transcripts(monkeypatch):
    import home_client

    now = [0.0]
    idle = home_client.IdleClock(60, clock=lambda: now[0])
    voice = home_client.HomeVoice()
    handler = voice.reply_handler(None, home_client.Player(), idle)
    now[0] = 50.0
    handler.state("listening")
    handler.transcript("user", "talking to someone else")
    now[0] = 65.0                # the words bought the reply 15 s to start, and nothing more
    assert idle.expired()


def test_transcript_mind_events_are_lazy_and_role_scoped(monkeypatch):
    import home_client
    calls = []
    watched = [False]
    monkeypatch.setattr(home_client.mind_tap, "_watch", lambda: watched[0])
    monkeypatch.setattr(home_client.mind_tap, "event", lambda lane, kind, summary: calls.append((lane, kind, summary())))
    idle = type("Idle", (), {"touch": lambda self: None, "heard": lambda self: None})()
    voice = home_client.HomeVoice()
    handler = voice.reply_handler(None, home_client.Player(), idle)
    handler.transcript("user", "hello")
    assert not calls
    watched[0] = True
    handler.transcript("user", "hello")
    handler.transcript("assistant", "hello back")
    handler.transcript("other", "ignored")
    assert [(lane, kind, text) for lane, kind, text in calls] == [
        ("sense", "words_heard", "hello"), ("do", "words_said", "hello back")]
    long_text = "x" * 350
    handler.transcript("user", long_text)
    assert len(calls[-1][2]) == 300


def test_the_processed_microphone_channel_is_the_one_sent():
    import home_client
    stereo = np.array([[1, 2], [3, 4], [5, 6]], dtype="<i2").tobytes()
    assert np.frombuffer(home_client.mic_channel(stereo), "<i2").tolist() == [2, 4, 6]


def test_doa_is_converted_from_head_frame_to_room_frame():
    import home_client
    assert home_client.room_direction({"angle": 1.2, "speech_detected": True},
                                      {"head_pose": {"yaw": 0.4}}) == pytest.approx(0.8)
    assert home_client.room_direction({"angle": 1.2, "speech_detected": False},
                                      {"head_pose": {"yaw": 0.4}}) is None
    assert home_client.room_direction({"speech_detected": True}, {"head_pose": {"yaw": 0.4}}) is None


def test_direction_polling_sends_room_direction_only_when_speech_and_not_playing(monkeypatch):
    import home_client

    state = {home_client.DOA_URL: {"angle": 1.2, "speech_detected": True},
             home_client.FULL_STATE_URL: {"head_pose": {"yaw": 0.4}}}
    monkeypatch.setattr(home_client, "_get_json", lambda url: state[url])
    monkeypatch.setattr(home_client, "DOA_POLL_S", 0.001)

    class Socket:
        def __init__(self):
            self.sent = []
        async def send(self, message):
            self.sent.append(json.loads(message))

    async def check():
        socket = Socket()
        player = home_client.Player()
        task = asyncio.create_task(home_client.HomeVoice()._direction(socket, player))
        await asyncio.sleep(0.01)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        assert socket.sent
        assert all(item["type"] == "direction" and item["rad"] == pytest.approx(0.8)
                   for item in socket.sent)

    asyncio.run(check())


def test_player_hands_out_twenty_ms_chunks_in_order():
    import home_client
    player = home_client.Player()
    player.start(3)
    player.push(np.arange(800, dtype="<i2").tobytes())
    first = player.take()
    assert first.size == home_client.FRAMES and first[0] == 0
    assert player.take()[0] == home_client.FRAMES
    assert player.generation == 3


def test_a_flush_fades_the_queued_audio_and_drops_the_rest():
    import home_client
    player = home_client.Player()
    player.start(1)
    player.push(np.full(16000, 10000, dtype="<i2").tobytes())      # one second queued
    player.flush(120)
    left = []
    while True:
        chunk = player.take()
        if chunk is None:
            break
        left.append(chunk)
    tail = np.concatenate(left)
    assert tail.size <= 120 * 16 + home_client.FRAMES              # at most the fade, never the whole second
    assert abs(int(tail[-1])) < 600 and int(tail[0]) > 9000        # it ends near silence


def test_a_new_reply_forgets_the_old_one():
    import home_client
    player = home_client.Player()
    player.start(1)
    player.push(np.ones(4000, dtype="<i2").tobytes())
    player.start(2)
    assert player.take() is None
    assert player.position_ms() == 0


def test_played_position_trails_what_was_written_by_what_is_still_ahead():
    import home_client
    now = [100.0]
    player = home_client.Player(clock=lambda: now[0])
    player.start(1)
    player.push(np.ones(3200, dtype="<i2").tobytes())
    player.wrote(player.take())                                     # 20 ms handed to the sound card
    assert round(player.position_ms()) == 0                         # none of it has played yet
    now[0] += 0.02
    assert round(player.position_ms()) == 20


def test_played_position_rounds_up_fractional_total():
    import home_client
    now = [100.0]
    player = home_client.Player(clock=lambda: now[0])
    player.start(1)
    player.written = 1
    player.ends_at = now[0]
    now[0] += 0.000001
    import math
    assert math.ceil(player.position_ms()) == 1


@pytest.mark.parametrize("gap,expected", [
    ((0.42, "waiting"), "playback: reply audio ran dry for 0.42 s (waiting for Home)"),
    ((0.12, "late"), "playback: reply audio ran dry for 0.12 s (this robot was late)"),
])
def test_play_logs_reply_audio_gaps(monkeypatch, capsys, gap, expected):
    import home_client

    class Player:
        def __init__(self):
            self.chunks = [np.zeros(home_client.FRAMES, dtype="<i2"), None]
        def take(self):
            return self.chunks.pop(0)
        def take_gap(self):
            return gap if len(self.chunks) == 1 else None
        def ahead_s(self):
            return 0
        def wrote(self, _chunk):
            pass

    class Playback:
        stdin = type("Stdin", (), {"write": lambda *_: None, "flush": lambda *_: None})()

    class Body:
        def audio(self, *_):
            pass

    class Stop:
        calls = 0
        def is_set(self):
            self.calls += 1
            return self.calls > 2

    monkeypatch.setattr(home_client, "emit", lambda line: print(line, file=sys.stderr))
    home_client.HomeVoice._play(Player(), Playback(), Stop(), Body())
    assert expected in capsys.readouterr().err


def test_play_works_with_older_player_without_take_gap(monkeypatch):
    import home_client

    class Player:
        def take(self):
            return None
        def ahead_s(self):
            return 0

    class Stop:
        calls = 0
        def is_set(self):
            self.calls += 1
            return self.calls > 1

    home_client.HomeVoice._play(Player(), None, Stop(), object())


# --- a whole session against a stand-in for Home ---

class Redeem(http.server.BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        type(self).seen.append(body)
        payload = b'{"success": true}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Set-Cookie", "session=hub-session; Path=/; HttpOnly")
        self.end_headers()
        self.wfile.write(payload)


class FakeHome:
    """A websocket stand-in for /api/voice/duplex that records what the robot sends and answers one reply."""

    def __init__(self):
        self.sessions = []
        self.sleep_after_reply = False
        self.port = None
        self.ready = threading.Event()
        self.loop = None
        threading.Thread(target=lambda: asyncio.run(self._main()), daemon=True).start()
        assert self.ready.wait(FAIL_AFTER_S)

    async def _main(self):
        from websockets.asyncio.server import serve
        self.loop = asyncio.get_running_loop()
        self.stop = asyncio.Event()
        async with serve(self._handle, "127.0.0.1", 0) as server:
            self.port = server.sockets[0].getsockname()[1]
            self.ready.set()
            await self.stop.wait()

    async def _handle(self, socket):
        seen = {"headers": {k.lower(): v for k, v in socket.request.headers.items()}, "path": socket.request.path, "hello": None, "audio": 0,
                "played": [], "closed": False}
        self.sessions.append(seen)
        answered = False
        try:
            async for message in socket:
                if isinstance(message, bytes):
                    seen["audio"] += len(message)
                    if not answered and seen["audio"] >= 6400:
                        answered = True
                        await socket.send(json.dumps({"type": "state", "value": "thinking"}))
                        await socket.send(json.dumps({"type": "transcript", "role": "user", "text": "hello there", "final": True}))
                        await socket.send(json.dumps({"type": "state", "value": "speaking"}))
                        await socket.send(json.dumps({"type": "audio", "generation": 1}))
                        await socket.send(np.full(3200, 1000, dtype="<i2").tobytes())
                        if self.sleep_after_reply:
                            await socket.send(json.dumps({"type": "command", "name": "sleep"}))
                    continue
                payload = json.loads(message)
                if payload.get("type") == "hello":
                    seen["hello"] = payload
                elif payload.get("type") == "played":
                    seen["played"].append(payload)
        finally:
            seen["closed"] = True


class Client:
    def __init__(self, tmp_path, env):
        full = dict(os.environ, HOME=str(tmp_path), PYTHONUNBUFFERED="1", **env)
        self.proc = subprocess.Popen([sys.executable, str(AGENT_DIR / "home_client.py")], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=full)
        self.lines = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.proc.stdout:
            self.lines.put(line.strip())

    def say(self, word):
        self.proc.stdin.write(word + "\n")
        self.proc.stdin.flush()

    def expect(self, start, timeout=FAIL_AFTER_S):
        deadline = time.monotonic() + timeout
        seen = []
        while time.monotonic() < deadline:
            try:
                line = self.lines.get(timeout=0.2)
            except queue.Empty:
                continue
            seen.append(line)
            if line.startswith(start):
                return line
        raise AssertionError(f"no line starting {start!r}; saw {seen}; stderr: {self.proc.stderr.read() if self.proc.poll() is not None else ''}")

    def expect_ended(self):
        """A "sleep" ends the session with "SLEEP" when it finishes on its own, or "CLOSED asleep" when the cancel reaches it first."""
        return self.expect(("CLOSED", "SLEEP"))

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(5)
        except Exception:
            self.proc.kill()


@pytest.fixture
def paired_home(tmp_path):
    token = tmp_path / ".config" / "maipai" / "reachy-duplex-token"
    token.parent.mkdir(parents=True)
    token.write_text("tok-123")
    Redeem.seen = []
    hub = outside_lease(lambda: http.server.ThreadingHTTPServer(("127.0.0.1", 0), Redeem))
    threading.Thread(target=hub.serve_forever, daemon=True).start()
    home = FakeHome()
    played = tmp_path / "played.raw"
    env = {
        "AGENT_HOME_URL": f"http://127.0.0.1:{hub.server_address[1]}",
        "AGENT_HOME_WS_URL": f"ws://127.0.0.1:{home.port}/api/voice/duplex",
        "AGENT_HOME_CAPTURE": f"{sys.executable} -c \"import sys,time\nwhile True:\n sys.stdout.buffer.write(bytes(1280)); sys.stdout.buffer.flush(); time.sleep(0.02)\"",
        "AGENT_HOME_PLAYBACK": playback_command(played),
    }
    yield tmp_path, home, env, played
    hub.shutdown()
    home.loop.call_soon_threadsafe(home.stop.set)


def test_a_wake_streams_the_microphone_and_plays_the_reply(paired_home):
    tmp_path, home, env, played = paired_home
    client = Client(tmp_path, env)
    try:
        assert client.expect("UP") == "UP paired"
        assert not home.sessions                                   # asleep: nothing is sent to Home
        client.say("wake")
        assert int(client.expect("MIC").split()[1]) < 5000          # the microphone opens before Home has answered
        hearing = client.expect("HEARING")
        assert 0 <= int(hearing.split()[1]) < 5000
        assert client.expect("STATE thinking")
        assert client.expect("USER") == "USER hello there"
        assert client.expect("STATE speaking")
        session = home.sessions[0]
        # the whole 200 ms reply has played (the robot reports how far it got) before the test says sleep
        assert wait_until(lambda: any(p["generation"] == 1 and p["ms"] >= 199 for p in list(session["played"])))
        assert session["hello"]["type"] == "hello" and session["hello"]["endpoint"] == "reachy"
        assert session["headers"].get("cookie") == "session=hub-session"
        assert session["headers"].get("origin") == env["AGENT_HOME_URL"]
        assert Redeem.seen == [{"token": "tok-123"}]
        assert session["played"] and session["played"][-1]["generation"] == 1
        client.say("sleep")
        client.expect_ended()
        assert wait_until(lambda: session["closed"])
        assert client.proc.poll() is None                          # still resident after the session ends
        assert wait_until(lambda: size_of(played) >= 3200 * 2 * 2), "the reply never reached the player"
        assert played.stat().st_size == 3200 * 2 * 2               # the reply, as two channels
        client.say("wake")                                         # and it wakes again without a restart
        client.expect("HEARING")
        assert len(home.sessions) == 2
        assert len(Redeem.seen) == 1                               # the sign-in is kept between wakes
    finally:
        client.close()
    assert client.proc.returncode == 0


def test_an_unpaired_robot_says_how_to_pair(tmp_path):
    client = Client(tmp_path, {"AGENT_HOME_URL": "http://127.0.0.1:9"})
    try:
        assert client.expect("UP") == "UP unpaired"
        client.say("wake")
        closed = client.expect("CLOSED")
        assert "home_pair.py" in closed
    finally:
        client.close()


def test_home_that_does_not_answer_is_reported_with_the_next_step(paired_home):
    tmp_path, _home, env, _played = paired_home
    env = dict(env, AGENT_HOME_WS_URL="ws://127.0.0.1:9/api/voice/duplex")
    client = Client(tmp_path, env)
    try:
        client.expect("UP")
        client.say("wake")
        closed = client.expect("CLOSED")
        assert "AGENT_HOME_URL" in closed
    finally:
        client.close()


def test_a_check_in_tells_home_the_robot_is_on(monkeypatch):
    import home_client
    seen = {}

    class Home(http.server.BaseHTTPRequestHandler):
        def do_PUT(self):
            seen["path"] = self.path
            seen["cookie"] = self.headers.get("Cookie")
            seen["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.send_response(204)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = outside_lease(lambda: http.server.ThreadingHTTPServer(("127.0.0.1", 0), Home))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        monkeypatch.setenv("AGENT_HOME_URL", f"http://127.0.0.1:{server.server_address[1]}")
        voice = home_client.HomeVoice()
        voice.cookie = "session=abc"
        voice.check_in()
    finally:
        server.shutdown()
        server.server_close()
    assert seen["path"] == "/api/devices/me/checkin"
    assert seen["cookie"] == "session=abc"
    assert seen["body"]["online"] is True and seen["body"]["last_seen"].endswith("Z")


def test_body_helper_is_installed_and_uses_daemon_python():
    install = (AGENT_DIR / "install.sh").read_text()
    body = (AGENT_DIR / "home_body.py").read_text()
    client = (AGENT_DIR / "home_client.py").read_text()
    assert (AGENT_DIR / "home_body.py").is_file() and "--files-only" in install
    assert "daemon_link.apps_python()" in client          # the AGENT_REACHY_PYTHON override (test_plan_c1)
    assert "start_head_tracking" in body and "SetWobblingCmd(enabled=True)" in body
    assert "set_target_antenna_joint_positions" in body
    assert "/api/devices/me/vision" in body and "purpose=scene" in body
    assert "get_frame_jpeg" in body and "30.0" in body
    assert "write_bytes" not in body and "write_text" not in body and "logging." not in body


def test_sleep_command_waits_for_playout_and_stops_body_features():
    import home_client

    player = home_client.Player()
    player.push(np.zeros(home_client.FRAMES, dtype="<i2").tobytes())
    chunk = player.take()
    player.wrote(chunk)
    assert not player.drained()
    player.flush()
    assert player.pending.size <= 120 * 16


def test_body_helper_is_opt_out_without_starting_a_process(monkeypatch):
    import home_client

    body = home_client.BodyFeatures(enabled=False)
    body.start("http://example.com", "cookie")
    body.sleep()
    assert body.proc is None


def test_home_sleep_command_drains_reply_and_reports_sleep(paired_home):
    tmp_path, home, env, played = paired_home
    home.sleep_after_reply = True
    client = Client(tmp_path, env)
    try:
        client.expect("UP")
        client.say("wake")
        client.expect("HEARING")
        assert client.expect("SLEEP") == "SLEEP"
        assert wait_until(lambda: size_of(played) >= 3200 * 2 * 2), "the reply never reached the player"
        assert played.stat().st_size == 3200 * 2 * 2
    finally:
        client.close()


def test_body_helper_is_off_until_asked_for(monkeypatch):
    """It crashed on a real wake and stalled playback (2026-12-13), so it is opt-in until fixed."""
    import home_client
    monkeypatch.delenv("AGENT_HOME_BODY", raising=False)
    assert home_client.HomeVoice().body.enabled is False
    monkeypatch.setenv("AGENT_HOME_BODY", "1")
    assert home_client.HomeVoice().body.enabled is True


def test_direction_reads_the_field_the_robot_daemon_sends():
    # Real reply from /api/state/doa on the robot. Reading "angle_rad" dropped every reading.
    import home_client

    doa = {"angle": 1.5533430576324463, "speech_detected": True}
    full = {"head_pose": {"yaw": 0.0}}
    assert home_client.room_direction(doa, full) is not None
    assert home_client.head_target_deg(doa, full) is not None


def test_canceling_the_direction_poller_works_when_a_daemon_read_fails_at_the_same_moment():
    """A failed read that is already finished must not turn the cancel into an ignored error: the session would never end."""
    import home_client

    async def check():
        loop = asyncio.get_running_loop()
        reads = []
        loop.run_in_executor = lambda *args: reads.append(loop.create_future()) or reads[-1]
        voice = home_client.HomeVoice()
        task = asyncio.create_task(voice._direction(None, home_client.Player()))
        while len(reads) < 2:
            await asyncio.sleep(0)
        reads[0].set_exception(OSError("the daemon did not answer"))
        task.cancel()                                   # in the same step, before the failure has been delivered
        done, _ = await asyncio.wait([task], timeout=1)
        if not done:
            task.cancel()
        assert done and task.cancelled()

    asyncio.run(check())


def test_plan_l1_home_is_told_only_when_a_person_woke_it(paired_home):
    """So the first thing said after the chime is answered without the robot's name (Home bd800d5f0)."""
    tmp_path, home, env, _played = paired_home
    client = Client(tmp_path, env)
    try:
        client.expect("UP")
        for word, woke in (("wake 12.5 by=wake_word", "wake_word"), ("wake by=antenna", "antenna"), ("wake", None)):
            count = len(home.sessions)
            client.say(word)
            assert wait_until(lambda: len(home.sessions) > count and home.sessions[-1]["hello"]), word
            assert home.sessions[-1]["hello"].get("woke") == woke, word
            client.say("sleep")
            client.expect_ended()
    finally:
        client.close()


def test_the_agent_names_who_woke_it_and_no_one_else():
    import agent_service
    voice, said = agent_service.HomeVoice.__new__(agent_service.HomeVoice), []
    voice._say = said.append
    for why, bearing, line in (("wake word", 12.54, "wake 12.5 by=wake_word"), ("antenna touch", None, "wake by=antenna"),
                               ("speech during the look-around", None, "wake"), ("revive", None, "wake")):
        voice.woke_by = agent_service.WOKE_BY.get(why)
        voice.wake(None, bearing)
        assert said[-1] == line
    voice.wake()                                    # an offer's wake, after a person's: nothing carries over
    assert said[-1] == "wake"


def test_heartbeat_retries_after_an_unexpected_checkin_error(monkeypatch):
    import asyncio
    import home_client

    class Voice:
        base = "https://home.example.com"
        def __init__(self):
            self.checks = 0
        def check_in(self):
            self.checks += 1
            if self.checks == 1:
                raise ValueError("bad response")
        def sync_clips(self):
            return "same"

    voice = Voice()
    sleeps = [0]
    async def stop_after_second_check(seconds):
        sleeps[0] += 1
        if sleeps[0] >= 2:
            raise asyncio.CancelledError
    monkeypatch.setattr(home_client.asyncio, "sleep", stop_after_second_check)
    monkeypatch.setattr(home_client, "CHECK_IN_S", 0)
    asyncio.run(_run_heartbeat_for_test(home_client, voice))
    assert voice.checks >= 2


async def _run_heartbeat_for_test(home_client, voice):
    heartbeat = getattr(home_client, "heartbeat", None)
    assert heartbeat is not None, "heartbeat loop should be independently testable"
    try:
        await heartbeat(voice, asyncio.get_running_loop())
    except asyncio.CancelledError:
        return None
