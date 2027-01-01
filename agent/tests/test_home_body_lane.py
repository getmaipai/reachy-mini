"""The body lane: audio never waits on the pipe, the robot falls back without media, and a silent session ends."""
import asyncio
import json
import queue
import threading
import time

import numpy as np
from playback_fake import FAIL_AFTER_S, playback_command, size_of, wait_until
from stand_ins import outside_lease


class BlockingStdin:
    """A pipe that takes the first line and then blocks until release.set(), like a slow child process."""

    def __init__(self):
        self.release = threading.Event()
        self.written = []

    def write(self, text):
        if not self.written:
            self.written.append(text)
            return len(text)
        self.release.wait(30)
        self.written.append(text)
        return len(text)

    def flush(self):
        pass


class FakeProc:
    def __init__(self):
        self.stdin = BlockingStdin()
        self.returncode = None

    def poll(self):
        return self.returncode

    def terminate(self):
        pass

    def wait(self, timeout=None):
        return 0


def test_audio_never_waits_on_the_pipe():
    import home_client

    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    chunk = np.zeros(home_client.FRAMES, dtype="<i2")
    started = time.monotonic()
    for _ in range(500):
        body.audio(chunk, 1_000_000_000)
    assert time.monotonic() - started < 1.0
    assert body.lines.qsize() <= home_client.PIPE_QUEUE


def test_a_full_queue_drops_the_oldest_audio_line_and_keeps_commands():
    import home_client

    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    body._writer = threading.Thread(target=lambda: None, daemon=True)   # the pipe never drains
    chunk = np.zeros(home_client.FRAMES, dtype="<i2")
    for index in range(200):
        body.audio(chunk, index)
    body._command("speak")
    lines = list(body.lines.queue)
    assert lines[-1].startswith(json.dumps({"command": "speak"}))
    assert len(lines) == home_client.PIPE_QUEUE
    assert all(json.loads(line)["command"] == "audio" for line in lines[:-1])


def test_a_second_session_gets_its_own_writer_and_queue(monkeypatch):
    import home_client

    procs = []

    def factory(*args, **kwargs):
        proc = FakeProc()
        procs.append(proc)
        return proc

    monkeypatch.setattr(home_client.subprocess, "Popen", factory)
    body = home_client.BodyFeatures(enabled=True)
    chunk = np.zeros(home_client.FRAMES, dtype="<i2")

    body.start("https://home.example.com", "cookie-one")
    first = body._writer
    body.sleep()
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and first.is_alive():
        time.sleep(0.01)
    assert not first.is_alive()

    body.start("https://home.example.com", "cookie-two")
    second = body._writer
    assert second is not first and second.is_alive()

    for index in range(20):
        body.audio(chunk, index)
    procs[1].stdin.release.set()                 # let the writer drain the queue instead of blocking after one line
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and len(procs[1].stdin.written) < 20:
        time.sleep(0.01)

    assert len(procs[1].stdin.written) == 20
    assert all(json.loads(line)["command"] == "audio" for line in procs[1].stdin.written)
    assert procs[0].stdin.written == ['{"command": "quit"}\n']      # the first process only ever saw its own quit
    assert body.lines.qsize() == 0
    assert sum(thread.is_alive() for thread in (first, second)) == 1


class StalledStdin:
    """A pipe that blocks on the first write until terminate() is called, like a child whose stdin stalled."""

    def __init__(self):
        self.release = threading.Event()
        self.written = []

    def write(self, text):
        self.release.wait(30)
        self.written.append(text)
        return len(text)

    def flush(self):
        pass


class StalledProc:
    def __init__(self):
        self.stdin = StalledStdin()
        self.returncode = None
        self.terminated = False

    def poll(self):
        return self.returncode

    def terminate(self):
        self.terminated = True
        self.stdin.release.set()

    def wait(self, timeout=None):
        return 0


def test_sleep_returns_when_the_writer_is_stuck_on_a_full_queue():
    import home_client

    body = home_client.BodyFeatures(enabled=True)
    proc = StalledProc()
    body.proc = proc
    body._start_writer()
    chunk = np.zeros(home_client.FRAMES, dtype="<i2")
    for _ in range(100):
        body.audio(chunk, 1_000_000_000)
    assert body.lines.qsize() == home_client.PIPE_QUEUE

    started = time.monotonic()
    body.sleep()
    elapsed = time.monotonic() - started

    assert elapsed < 3.0
    assert proc.terminated
    assert body.proc is None


def test_open_robot_falls_back_to_no_media(capsys):
    import home_body

    calls = []

    def factory(media_backend="default"):
        calls.append(media_backend)
        if media_backend == "default":
            raise RuntimeError("camera IPC is down")
        return object()

    robot = home_body.open_robot(factory)
    assert robot is not None
    assert calls == ["default", "no_media"]
    assert capsys.readouterr().err.count("\n") == 1


def test_open_robot_keeps_media_when_it_works(capsys):
    import home_body

    seen = []
    robot = home_body.open_robot(lambda **kwargs: seen.append(kwargs) or kwargs["media_backend"])
    assert robot == "default" and seen == [{"media_backend": "default"}]
    assert capsys.readouterr().err == ""


class FakeResponse:
    def __init__(self, status=200):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return b"{}"


def test_acquire_media_posts_to_the_daemon(capsys):
    import home_body

    seen = []

    def opener(request, **kwargs):
        seen.append((request, kwargs.get("timeout")))
        return FakeResponse()

    assert home_body.acquire_media(opener=opener) is True
    request, timeout = seen[0]
    assert request.full_url == "http://127.0.0.1:8000/api/media/acquire"
    assert request.get_method() == "POST"
    assert timeout == 8
    assert capsys.readouterr().err == ""


def test_acquire_media_returns_false_when_the_opener_raises(capsys):
    import home_body

    def opener(request, **kwargs):
        raise OSError("the daemon is asleep")

    assert home_body.acquire_media(opener=opener) is False
    err = capsys.readouterr().err.strip().splitlines()
    assert len(err) == 1 and "OSError" in err[0]


def test_the_scene_upload_waits_thirty_seconds():
    import pathlib

    source = pathlib.Path(__file__).resolve().parents[1].joinpath("home_body.py").read_text()
    assert "purpose=scene" in source
    assert "timeout=30" in source


def test_idle_clock_expires_only_when_silent():
    import home_client

    now = [100.0]
    idle = home_client.IdleClock(60, clock=lambda: now[0])
    assert not idle.expired()
    now[0] += 59.0
    assert not idle.expired()
    now[0] += 1.0
    assert idle.expired()
    idle.touch()
    assert not idle.expired()
    now[0] += 30.0
    assert not idle.expired(speaking=True)          # Home is talking: it is not idle yet
    now[0] += 31.0
    assert idle.expired(speaking=True) is False
    assert idle.expired()


def test_idle_seconds_come_from_the_environment(monkeypatch):
    import home_client

    monkeypatch.setenv("AGENT_HOME_IDLE_S", "7.5")
    assert home_client.HomeVoice().idle_seconds == 7.5
    monkeypatch.delenv("AGENT_HOME_IDLE_S", raising=False)
    monkeypatch.delenv("AGENT_AUTO_SLEEP_MIN", raising=False)
    assert home_client.HomeVoice().idle_seconds == 600.0      # the default ten quiet minutes
    monkeypatch.setenv("AGENT_AUTO_SLEEP_MIN", "2.5")
    assert home_client.HomeVoice().idle_seconds == 150.0


def test_zero_quiet_minutes_means_the_session_never_expires(monkeypatch):
    import home_client

    monkeypatch.setenv("AGENT_AUTO_SLEEP_MIN", "0")
    voice = home_client.HomeVoice()
    assert voice.idle_seconds == 0.0
    now = [100.0]
    idle = home_client.IdleClock(voice.idle_seconds, clock=lambda: now[0])
    now[0] += 3600.0
    assert not idle.expired()
    assert not idle.expired(speaking=True)


class FakeManager:
    """The stock movement engine, as far as home_body is concerned."""

    def __init__(self):
        self.calls = []

    def set_speaking(self, value):
        self.calls.append(("speaking", value))

    def set_listening(self, value):
        self.calls.append(("listening", value))


def test_each_state_moves_the_stock_engine_the_same_way():
    import home_body

    manager = FakeManager()
    home_body.apply_state(manager, "speak")
    assert manager.calls == [("speaking", True), ("listening", False)]
    manager.calls.clear()
    home_body.apply_state(manager, "thinking")
    assert manager.calls == [("listening", True), ("speaking", False)]
    manager.calls.clear()
    home_body.apply_state(manager, "listening")
    assert manager.calls == [("speaking", False), ("listening", False)]
    manager.calls.clear()
    home_body.apply_state(manager, "stop")
    assert manager.calls == [("speaking", False), ("listening", False)]
    manager.calls.clear()
    home_body.apply_state(manager, "quit")
    assert manager.calls == []


def test_a_session_without_a_movement_engine_still_takes_commands():
    import home_body

    home_body.apply_state(None, "speak")


def sleep_reason(rest):
    """The reason the kit gives a SLEEP event line, as in its main loop."""
    import agent_service

    return (f"no one talked for {agent_service.AUTO_SLEEP_MIN:g} min" if rest == "quiet"
            else "Home requested sleep")


def sleep_branch(monkeypatch, rest):
    """Run the kit's SLEEP handling for one event line and return what it logged."""
    import agent_service

    class FakeHome:
        def __init__(self):
            self.active = True
            self.said = []

        def sleep(self):
            self.active = False
            self.said.append("sleep")

    service = agent_service.Companion.__new__(agent_service.Companion)
    service.app = "conversation"
    service.app_running = True
    service.last_talk = 0
    service.cooldown = 0
    service.busy = None
    service.home = FakeHome()
    events = []
    monkeypatch.setattr(agent_service, "log", lambda message: events.append(message))
    monkeypatch.setattr(service, "_run", lambda fn, *args: events.append(fn(*args)))
    monkeypatch.setattr(agent_service.time, "sleep", lambda s: None)
    monkeypatch.setattr(agent_service, "post", lambda path, *a, **k: events.append(("post", path)))
    word, _, reason = f"SLEEP {rest}".partition(" ")
    if word == "SLEEP" and service.home.active:
        service._run(service._sleep_home, sleep_reason(reason), 0.3)
    return events


def test_a_quiet_sleep_names_the_quiet_minutes_and_an_asked_one_names_home(monkeypatch):
    import agent_service

    monkeypatch.setattr(agent_service, "AUTO_SLEEP_MIN", 10.0)
    assert any("no one talked for 10 min" in line for line in sleep_branch(monkeypatch, "quiet"))
    assert any("Home requested sleep" in line for line in sleep_branch(monkeypatch, "asked"))


class HomeClient:
    """The resident client run as a real process against a stand-in for Home."""

    def __init__(self, tmp_path, duplex, env):
        import http.server
        import os
        import pathlib
        import queue
        import subprocess
        import sys

        self.agent = pathlib.Path(__file__).resolve().parents[1]
        token = tmp_path / ".config" / "maipai" / "reachy-duplex-token"
        token.parent.mkdir(parents=True)
        token.write_text("tok-123")

        class Redeem(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                self.rfile.read(int(self.headers.get("Content-Length", 0)))
                payload = b'{"success": true}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Set-Cookie", "session=hub-session; Path=/; HttpOnly")
                self.end_headers()
                self.wfile.write(payload)

        from websockets.asyncio.server import serve

        async def main():
            async with serve(duplex, "127.0.0.1", 0) as server:
                self.port = server.sockets[0].getsockname()[1]
                await asyncio.Event().wait()

        self.hub = outside_lease(lambda: http.server.ThreadingHTTPServer(("127.0.0.1", 0), Redeem))
        threading.Thread(target=self.hub.serve_forever, daemon=True).start()
        def run_home():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            loop.run_until_complete(main())

        self.thread = threading.Thread(target=run_home, daemon=True)
        self.thread.start()
        assert wait_until(lambda: hasattr(self, "port")), "the duplex stand-in never opened its socket"

        self.played = tmp_path / "played.raw"
        full = dict(os.environ, HOME=str(tmp_path), PYTHONUNBUFFERED="1",
                    AGENT_HOME_URL=f"http://127.0.0.1:{self.hub.server_address[1]}",
                    AGENT_HOME_WS_URL=f"ws://127.0.0.1:{self.port}/api/voice/duplex",
                    AGENT_HOME_CAPTURE=(f"{sys.executable} -c \"import sys,time\nwhile True:\n"
                                      " sys.stdout.buffer.write(bytes(1280)); sys.stdout.buffer.flush(); time.sleep(0.02)\""),
                    AGENT_HOME_PLAYBACK=playback_command(self.played),
                    **env)
        self.proc = subprocess.Popen([sys.executable, "-u", str(self.agent.joinpath("home_client.py"))],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     text=True, env=full)
        self.lines = queue.Queue()
        threading.Thread(target=lambda: [self.lines.put(line.strip()) for line in self.proc.stdout], daemon=True).start()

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
        raise AssertionError(f"no line starting {start!r}; saw {seen}; stderr: "
                             f"{self.proc.stderr.read() if self.proc.poll() is not None else ''}")

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(5)
        except Exception:
            self.proc.kill()
        self.hub.shutdown()


def test_home_sleep_command_drains_reply_and_reports_sleep(tmp_path):
    """Home's sleep command ends the session once the reply has played, and says it was asked for."""
    async def duplex(socket):
        answered = False
        async for message in socket:
            if isinstance(message, bytes):
                if not answered:
                    answered = True
                    await socket.send(json.dumps({"type": "state", "value": "speaking"}))
                    await socket.send(np.full(3200, 1000, dtype="<i2").tobytes())
                    await socket.send(json.dumps({"type": "command", "name": "sleep"}))
                continue

    client = HomeClient(tmp_path, duplex, {})
    try:
        client.expect("UP")
        client.say("wake")
        client.expect("HEARING")
        assert client.expect("SLEEP") == "SLEEP"
        assert wait_until(lambda: size_of(client.played) >= 3200 * 2 * 2), "the reply never reached the player"
        assert client.played.stat().st_size == 3200 * 2 * 2          # the reply, as two channels
    finally:
        client.close()


def test_the_idle_clock_ends_a_session_and_reports_quiet_end_to_end(tmp_path):
    """A quiet session ends on its own clock, and the kit is told it was quiet."""
    async def duplex(socket):
        await socket.send(json.dumps({"type": "state", "value": "listening"}))
        async for message in socket:
            if isinstance(message, bytes):
                continue

    client = HomeClient(tmp_path, duplex, {"AGENT_HOME_IDLE_S": "1"})
    try:
        client.expect("UP")
        client.say("wake")
        client.expect("HEARING")
        assert client.expect("SLEEP") == "SLEEP quiet"
    finally:
        client.close()


def test_the_idle_clock_ends_a_session_and_reports_quiet(tmp_path):
    """A quiet session ends on its own clock, and the kit is told it was quiet."""
    import http.server
    import json
    import os
    import pathlib
    import queue
    import subprocess
    import sys

    agent = pathlib.Path(__file__).resolve().parents[1]
    token = tmp_path / ".config" / "maipai" / "reachy-duplex-token"
    token.parent.mkdir(parents=True)
    token.write_text("tok-123")

    class Redeem(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            payload = b'{"success": true}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Set-Cookie", "session=hub-session; Path=/; HttpOnly")
            self.end_headers()
            self.wfile.write(payload)

    from websockets.asyncio.server import serve

    async def duplex(socket):
        await socket.send(json.dumps({"type": "state", "value": "listening"}))
        async for message in socket:
            if isinstance(message, bytes):
                continue

    hub = outside_lease(lambda: http.server.ThreadingHTTPServer(("127.0.0.1", 0), Redeem))
    threading.Thread(target=hub.serve_forever, daemon=True).start()
    ready = threading.Event()
    holder = {}

    async def main():
        async with serve(duplex, "127.0.0.1", 0) as server:
            holder["port"] = server.sockets[0].getsockname()[1]
            ready.set()
            await asyncio.Event().wait()

    def run_home():
        asyncio.run(main())

    threading.Thread(target=run_home, daemon=True).start()
    assert ready.wait(FAIL_AFTER_S)
    port = holder["port"]
    played = tmp_path / "played.raw"
    env = {
        "AGENT_HOME_URL": f"http://127.0.0.1:{hub.server_address[1]}",
        "AGENT_HOME_WS_URL": f"ws://127.0.0.1:{port}/api/voice/duplex",
        "AGENT_HOME_CAPTURE": (f"{sys.executable} -c \"import sys,time\nwhile True:\n"
                             " sys.stdout.buffer.write(bytes(1280)); sys.stdout.buffer.flush(); time.sleep(0.02)\""),
        "AGENT_HOME_PLAYBACK": playback_command(played),
        "AGENT_HOME_IDLE_S": "1",
    }
    proc = subprocess.Popen([sys.executable, "-u", str(agent.joinpath("home_client.py"))], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            env=dict(os.environ, HOME=str(tmp_path), PYTHONUNBUFFERED="1", **env))
    lines = queue.Queue()
    threading.Thread(target=lambda: [lines.put(line.strip()) for line in proc.stdout], daemon=True).start()

    def expect(start, timeout=FAIL_AFTER_S):
        deadline = time.monotonic() + timeout
        seen = []
        while time.monotonic() < deadline:
            try:
                line = lines.get(timeout=0.2)
            except queue.Empty:
                continue
            seen.append(line)
            if line.startswith(start):
                return line
        raise AssertionError(f"no line starting {start!r}; saw {seen}")

    try:
        expect("UP")
        proc.stdin.write("wake\n")
        proc.stdin.flush()
        expect("HEARING")
        assert expect("SLEEP") == "SLEEP quiet"
    finally:
        try:
            proc.stdin.close()
            proc.wait(5)
        except Exception:
            proc.kill()
        hub.shutdown()


def test_state_forwards_every_conversation_phase():
    import home_client

    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    body.state("speaking")
    body.state("listening")
    body.state("thinking")
    body.state("idle")
    lines = list(body.lines.queue)
    names = [json.loads(line)["command"] for line in lines]
    assert [name for name in names if name != "scan" and not name.startswith("listen_")] == ["speak", "listening", "thinking"]
    assert [name for name in names if name.startswith("listen_")] == ["listen_off", "listen_on", "listen_off"]   # the pose, beside them


def test_state_is_dropped_when_the_helper_is_gone():
    import home_client

    body = home_client.BodyFeatures(enabled=True)
    proc = FakeProc()
    proc.returncode = 0
    body.proc = proc
    body.state("speaking")
    assert body.lines.qsize() == 0


def test_the_motion_loop_wakes_twenty_times_a_second_and_drains_every_frame():
    import pathlib

    source = pathlib.Path(__file__).resolve().parents[1].joinpath("home_body.py").read_text()
    assert "LOOP_S = 0.02" in source
    assert "audio_frames.get_nowait()" in source
    assert "MovementManager(current_robot=robot)" in source
    assert "manager.stop(reset_to_neutral=False)" in source
    assert "AGENT_HOME_SCENE_S" in source


def test_the_helper_runs_on_the_apps_venv_python(monkeypatch):
    import home_client

    monkeypatch.delenv("AGENT_REACHY_PYTHON", raising=False)
    seen = {}

    def factory(command, **kwargs):
        seen["command"] = command
        return FakeProc()

    monkeypatch.setattr(home_client.subprocess, "Popen", factory)
    body = home_client.BodyFeatures(enabled=True)
    body.start("https://home.example.com", "cookie")
    assert seen["command"][0] == "/venvs/apps_venv/bin/python"

    monkeypatch.setenv("AGENT_REACHY_PYTHON", "/opt/other/bin/python")
    body.sleep()
    body.start("https://home.example.com", "cookie")
    assert seen["command"][0] == "/opt/other/bin/python"


def test_the_body_helper_reads_stdin_before_the_slow_import():
    import pathlib

    source = pathlib.Path(__file__).resolve().parents[1].joinpath("home_body.py").read_text()
    assert source.index("threading.Thread(target=read_audio") < source.index("from reachy_mini import ReachyMini")
    assert "open_robot" in source and 'media_backend="no_media"' in source

def test_a_sleep_home_asked_for_logs_the_words_home_heard():
    """Owner, 2027-01-01: Home sent the robot to sleep 9 s after a wake and nothing on the robot said which words Home took
    as a sleep request. The log line now carries them, so a misheard line can be told from a real one."""
    import agent_service

    assert agent_service.sleep_why("", ("Good night.", 100.0), 103.0) == 'Home requested sleep (Home heard: "Good night.")'
    assert agent_service.sleep_why("", None, 103.0) == "Home requested sleep (Home sent no words for it)"
    assert agent_service.sleep_why("", ("an old line", 10.0), 103.0) == "Home requested sleep (Home sent no words for it)"
    assert agent_service.sleep_why("quiet", ("Good night.", 100.0), 103.0).startswith("no one talked for")
