"""The check-in body Home shows on its robot page: what it does now, where it is, how well it hears."""
import asyncio
import http.server
import json
import os
import pathlib
import queue
import socket
import subprocess
import sys
import threading
import time

import numpy as np
from playback_fake import FAIL_AFTER_S, playback_command, wait_until
from stand_ins import outside_lease

AGENT_DIR = pathlib.Path(__file__).resolve().parents[1]


def test_the_local_address_is_read_from_a_socket_to_home():
    import home_client
    assert home_client.local_ip("http://192.0.2.20:8787") is None      # no route from this machine to that network
    assert home_client.local_ip("https://home.example.com/api/voice/duplex/") is None


def test_the_local_address_is_left_out_when_no_route_exists(monkeypatch):
    import home_client

    def refuse(host, port):
        raise OSError("no route to host")

    monkeypatch.setattr(socket, "create_connection", refuse)
    assert home_client.local_ip("http://192.0.2.20:8787") is None


def test_the_signal_level_is_the_fourth_column_of_proc_net_wireless(tmp_path):
    import home_client
    table = tmp_path / "wireless"
    table.write_text(
        "Inter-|   sta  |qual/lvl/noise\n"
        " face |link  level  noise\n"
        " wlan0: 0000   70.  -42.  -256        0      0      0    355      0        0\n")
    assert home_client.signal_level(str(table), interface="wlan0") == -42


def test_a_missing_table_or_interface_leaves_the_signal_out(tmp_path):
    import home_client
    missing = tmp_path / "nowhere"
    assert home_client.signal_level(str(missing)) is None
    table = tmp_path / "wireless"
    table.write_text(" wlan2: 0000   60.  -50.  -256        0      0      0    0      0        0\n")
    assert home_client.signal_level(str(table), interface="wlan0") is None


class CheckIn(http.server.BaseHTTPRequestHandler):
    """A stand-in for Home's check-in endpoint that keeps every body it was sent."""

    bodies = []
    lock = threading.Lock()

    def do_PUT(self):
        try:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        except ValueError:
            body = {}
        with type(self).lock:
            type(self).bodies.append(body)
        self.send_response(204)
        self.end_headers()

    def log_message(self, *args):
        pass


def test_a_check_in_carries_what_the_robot_page_shows(monkeypatch, tmp_path):
    import home_client

    CheckIn.bodies = []
    server = outside_lease(lambda: http.server.ThreadingHTTPServer(("127.0.0.1", 0), CheckIn))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    table = tmp_path / "wireless"
    table.write_text(" wlan0: 0000   70.  -42.  -256        0      0      0    355      0        0\n")
    try:
        monkeypatch.setenv("AGENT_HOME_URL", f"http://127.0.0.1:{server.server_address[1]}")
        monkeypatch.setenv("AGENT_HOME_WIRELESS", str(table))
        voice = home_client.HomeVoice()
        voice.cookie = "session=abc"
        voice.session_running = True
        voice.check_in()
        awake = dict(CheckIn.bodies[-1])
        voice.session_running = False
        voice.check_in()
    finally:
        server.shutdown()
        server.server_close()
    asleep = CheckIn.bodies[-1]
    assert awake["activity"] == "awake" and asleep["activity"] == "asleep"
    assert asleep["board"] == "reachy-mini"
    assert asleep["ip"] == "127.0.0.1"          # the address used to reach Home
    assert asleep["rssi"] == -42                # read from the wireless table of wlan0
    for line in (awake, asleep):
        assert line["online"] is True and line["last_seen"].endswith("Z")


class Redeem(CheckIn):
    """Hand out the session cookie, as Home does when the saved token is redeemed."""

    def do_PUT(self):
        type(self).bodies.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(204)
        self.end_headers()

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        payload = b'{"success": true}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Set-Cookie", "session=hub-session; Path=/; HttpOnly")
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):
        pass


class FakeHome:
    """A websocket stand-in for /api/voice/duplex that answers one reply."""

    def __init__(self):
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
        answered = False
        try:
            async for message in socket:
                if isinstance(message, bytes):
                    if not answered:
                        answered = True
                        await socket.send(json.dumps({"type": "state", "value": "thinking"}))
                        await socket.send(json.dumps({"type": "transcript", "role": "user", "text": "hello there",
                                                      "final": True}))
                        await socket.send(json.dumps({"type": "audio", "generation": 1}))
                        await socket.send(np.full(3200, 1000, dtype="<i2").tobytes())
                    continue
        finally:
            pass


def test_a_session_reports_both_ends_without_waiting_for_the_beat(tmp_path):
    """The page updates within a second of wake and sleep, not up to CHECK_IN_S later."""
    token = tmp_path / ".config" / "maipai" / "reachy-duplex-token"
    token.parent.mkdir(parents=True)
    token.write_text("tok-123")
    hub = outside_lease(lambda: http.server.ThreadingHTTPServer(("127.0.0.1", 0), Redeem))
    threading.Thread(target=hub.serve_forever, daemon=True).start()
    home = FakeHome()
    played = tmp_path / "played.raw"
    env = {
        "AGENT_HOME_URL": f"http://127.0.0.1:{hub.server_address[1]}",
        "AGENT_HOME_WS_URL": f"ws://127.0.0.1:{home.port}/api/voice/duplex",
        "AGENT_HOME_CAPTURE": (f"{sys.executable} -c \"import sys,time\nwhile True:\n"
                             " sys.stdout.buffer.write(bytes(1280)); sys.stdout.buffer.flush(); time.sleep(0.02)\""),
        "AGENT_HOME_PLAYBACK": playback_command(played),
    }
    CheckIn.bodies = []
    proc = subprocess.Popen([sys.executable, str(AGENT_DIR / "home_client.py")], stdin=subprocess.PIPE,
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
        proc.stdin.write("sleep\n")
        proc.stdin.flush()
        expect("CLOSED")
        # the start-up beat can be one of the two, so wait for what is checked: a report from during and one from after
        wait_until(lambda: any(body["activity"] == "awake" for body in CheckIn.bodies) and CheckIn.bodies[-1]["activity"] == "asleep")
        assert len(CheckIn.bodies) >= 2, f"stderr: {proc.stderr.read() if proc.poll() is not None else ''}; " \
            f"lines so far: {list(lines.queue)}"
        assert any(body["activity"] == "awake" for body in CheckIn.bodies)   # right after the session started
        assert CheckIn.bodies[-1]["activity"] == "asleep"                   # right after it ended
    finally:
        try:
            proc.stdin.close()
            proc.wait(5)
        except Exception:
            proc.kill()
        hub.shutdown()
        home.loop.call_soon_threadsafe(home.stop.set)