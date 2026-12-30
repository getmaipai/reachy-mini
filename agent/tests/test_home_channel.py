"""PERCEPT-57: the robot opens Home's command channel, hands each command to the agent and acknowledges it (a real websocket server, no spies)."""
import asyncio
import json
import queue
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import home_channel  # noqa: E402
from stand_ins import outside_lease


class FakeVoice:
    base = "http://192.0.2.20:8787"
    cookie = "session=abc"

    def __init__(self):
        import home_ports
        self.ports = home_ports.HomePorts(self.base, state_path="/nonexistent/ports.json")

    def sign_in(self):
        return self.cookie


def serve(commands, got, ready):
    """A stand-in for Home: sends each command once connected, records every frame the robot sends and the headers."""
    from websockets.asyncio.server import serve as ws_serve

    async def handler(ws):
        got["headers"] = {k.lower(): v for k, v in ws.request.headers.items()}
        for command in commands:
            await ws.send(json.dumps(command))
        async for raw in ws:
            got.setdefault("frames", []).append(json.loads(raw))

    async def main():
        async with ws_serve(handler, "127.0.0.1", 0) as server:
            got["port"] = server.sockets[0].getsockname()[1]
            ready.set()
            await asyncio.Future()

    threading.Thread(target=lambda: asyncio.run(main()), daemon=True).start()


def wait_for(check, seconds=8):
    end = time.time() + seconds
    while time.time() < end:
        if check():
            return True
        time.sleep(0.05)
    return False


def test_an_offer_reaches_the_agent_and_is_acknowledged():
    got, ready, handled = {}, threading.Event(), []
    command = {"type": "device-command", "id": "1:0:ab:uuid", "kind": "offer",
               "payload": {"offer_id": "o1", "non_personal_line": "I have something for you."}}
    serve([command], got, ready)
    assert ready.wait(5)
    channel = home_channel.HomeChannel(FakeVoice(), lambda kind, payload: handled.append((kind, payload)),
                                       url=f"ws://127.0.0.1:{got['port']}/api/devices/me/events", heartbeat_s=0.2)
    channel.start()
    try:
        assert wait_for(lambda: any(f.get("type") == "ack" for f in got.get("frames", [])))
        assert handled == [("offer", {"offer_id": "o1", "non_personal_line": "I have something for you."})]
        assert {"type": "ack", "id": "1:0:ab:uuid"} in got["frames"]
        assert got["headers"]["cookie"] == "session=abc"
        assert wait_for(lambda: any(f.get("type") == "heartbeat" for f in got.get("frames", [])))
    finally:
        channel.stop()


def test_a_command_the_agent_cannot_use_is_still_acknowledged_and_the_channel_stays_open():
    got, ready = {}, threading.Event()
    commands = [{"type": "device-command", "id": f"{i}:0:ab:u", "kind": "offer", "payload": {}} for i in (1, 2)]
    serve(commands, got, ready)
    assert ready.wait(5)

    def broken(kind, payload):
        raise RuntimeError("no handler")

    channel = home_channel.HomeChannel(FakeVoice(), broken, log=lambda *_: None,
                                       url=f"ws://127.0.0.1:{got['port']}/api/devices/me/events", heartbeat_s=5)
    channel.start()
    try:
        assert wait_for(lambda: len([f for f in got.get("frames", []) if f.get("type") == "ack"]) == 2)
    finally:
        channel.stop()


def test_the_address_is_the_channel_path_behind_homes_address():
    assert home_channel.channel_url("https://home.example.com/") == "wss://home.example.com/api/devices/me/events"
    assert home_channel.channel_url("http://192.0.2.20:8787") == "ws://192.0.2.20:8787/api/devices/me/events"


def test_plan_ah7_reconnect_delay_is_one_value():
    """The reconnect wait is a single delay in seconds, not a growing schedule."""
    from websockets.asyncio.server import serve as ws_serve

    backoff = 0.1
    count = {"n": 0}
    marks = []
    got, ready = {}, threading.Event()

    async def handler(ws):
        count["n"] += 1
        marks.append(("open", count["n"], time.monotonic()))
        await ws.send(json.dumps({"type": "device-command", "id": f"{count['n']}:0:ab:u", "kind": "offer", "payload": {}}))
        async for _ in ws:
            if count["n"] == 1:
                marks.append(("closed", 1, time.monotonic()))
                await ws.close()
                return

    async def main():
        async with ws_serve(handler, "127.0.0.1", 0) as server:
            got["port"] = server.sockets[0].getsockname()[1]
            ready.set()
            await asyncio.Future()

    threading.Thread(target=lambda: asyncio.run(main()), daemon=True).start()
    assert ready.wait(5)
    channel = home_channel.HomeChannel(FakeVoice(), lambda k, p: None, log=lambda *_: None,
                                       url=f"ws://127.0.0.1:{got['port']}/api/devices/me/events", heartbeat_s=5, backoff=backoff)
    channel.start()
    try:
        assert wait_for(lambda: count["n"] == 2)
    finally:
        channel.stop()

    closed = [when for kind, _, when in marks if kind == "closed"]
    reopened = [when for kind, n, when in marks if kind == "open" and n == 2]
    assert closed and reopened
    delay = reopened[0] - closed[0]
    # A growing schedule would make the second wait several times longer; a single delay stays close to the configured value.
    assert backoff <= delay < 3 * backoff, f"the reconnect wait drifted off the single delay: {delay:.3f}s for a {backoff}s backoff"


def test_plan_ah8_no_unused_last_id():
    """The channel itself remembers the last acknowledged command id, so after a drop Home must not see a
    second client re-send a command that was already handled. HomeChannel keeps no last_id of its own; a
    stray one on the seam would mean two sources of truth about what was handled."""
    assert not hasattr(home_channel.HomeChannel, "last_id")

    from websockets.asyncio.server import serve as ws_serve

    got, ready = {}, threading.Event()

    async def handler(ws):
        got["id"] = getattr(ws, "id", None)
        command = {"type": "device-command", "id": "9:0:ab:u", "kind": "offer", "payload": {}}
        await ws.send(json.dumps(command))
        async for raw in ws:
            frame = json.loads(raw)
            got.setdefault("frames", []).append(frame)
            if frame.get("type") == "ack" and frame.get("id") == "9:0:ab:u":
                await ws.close()
                return

    async def main():
        async with ws_serve(handler, "127.0.0.1", 0) as server:
            got["port"] = server.sockets[0].getsockname()[1]
            ready.set()
            await asyncio.Future()

    threading.Thread(target=lambda: asyncio.run(main()), daemon=True).start()
    assert ready.wait(5)
    url = f"ws://127.0.0.1:{got['port']}/api/devices/me/events"
    channel = home_channel.HomeChannel(FakeVoice(), lambda k, p: None, log=lambda *_: None,
                                       url=url, heartbeat_s=5, backoff=0.1)
    channel.start()
    try:
        def closed_then_reopened():
            frames = got.get("frames", [])
            return (any(f.get("type") == "ack" and f.get("id") == "9:0:ab:u" for f in frames)
                    and len([f for f in frames if f.get("type") == "ack" and f.get("id") == "9:0:ab:u"]) == 2)
        assert wait_for(closed_then_reopened), f"no ack on the second connection: {got.get('frames', [])}"
    finally:
        channel.stop()


def test_it_reconnects_after_the_connection_drops():
    got, ready, handled = {}, threading.Event(), []
    from websockets.asyncio.server import serve as ws_serve
    count = {"n": 0}

    async def handler(ws):
        count["n"] += 1
        await ws.send(json.dumps({"type": "device-command", "id": f"{count['n']}:0:ab:u", "kind": "offer", "payload": {}}))
        async for _ in ws:
            if count["n"] == 1:
                await ws.close()
                return

    async def main():
        async with ws_serve(handler, "127.0.0.1", 0) as server:
            got["port"] = server.sockets[0].getsockname()[1]
            ready.set()
            await asyncio.Future()

    threading.Thread(target=lambda: asyncio.run(main()), daemon=True).start()
    assert ready.wait(5)
    channel = home_channel.HomeChannel(FakeVoice(), lambda k, p: handled.append(k), log=lambda *_: None,
                                       url=f"ws://127.0.0.1:{got['port']}/api/devices/me/events", heartbeat_s=0.1, backoff=0.1)
    channel.start()
    try:
        assert wait_for(lambda: len(handled) == 2)
    finally:
        channel.stop()


def test_the_companion_opens_the_channel_with_the_real_voice_and_signs_in_itself(monkeypatch, tmp_path):
    """The real Companion and the real HomeVoice (no fake): the channel redeems the saved device token over HTTP, opens the socket with that
    cookie, an offer wakes a Home session, and the command is acknowledged."""
    import http.server
    import agent_service

    got, ready = {}, threading.Event()
    serve([{"type": "device-command", "id": "7:0:ab:u", "kind": "offer", "payload": {"offer_id": "o1"}}], got, ready)
    assert ready.wait(5)

    redeemed = []

    class Home(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            redeemed.append((self.path, json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")))
            self.send_response(200)
            self.send_header("Set-Cookie", "maipai_session=real-cookie; Path=/; HttpOnly")
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"{}")

        def log_message(self, *_):
            pass

    http_server = outside_lease(lambda: http.server.HTTPServer(("127.0.0.1", 0), Home))
    threading.Thread(target=http_server.serve_forever, daemon=True).start()
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / ".config" / "maipai").mkdir(parents=True)
    (tmp_path / ".config" / "maipai" / "reachy-duplex-token").write_text("device-token-1")
    monkeypatch.setenv("AGENT_HOME_URL", f"http://127.0.0.1:{http_server.server_address[1]}")

    companion = agent_service.Companion.__new__(agent_service.Companion)
    companion.home = agent_service.HomeVoice(events=None)
    woke = []
    companion.home.wake = lambda since=None: woke.append(1)
    companion.handling, companion.app_running, companion.last_talk = None, False, 0
    companion.stop_listener = lambda: None
    monkeypatch.setattr(home_channel, "channel_url", lambda base: f"ws://127.0.0.1:{got['port']}/api/devices/me/events")
    for name in ("post", "set_volume_now", "enable_wake_motors"):
        monkeypatch.setattr(agent_service, name, lambda *a, **k: None)     # no daemon here
    channel = companion.start_home_channel()
    try:
        assert wait_for(lambda: any(f.get("type") == "ack" for f in got.get("frames", []))), "no ack: the channel never opened"
        assert woke == [1] and companion.app_running is True
        assert redeemed == [("/api/auth/devices/redeem", {"token": "device-token-1"})]
        assert got["headers"]["cookie"] == "maipai_session=real-cookie"
    finally:
        channel.stop()
        http_server.shutdown()


def test_the_channel_trusts_the_household_certificate_over_tls(tmp_path, monkeypatch):
    """Home over https with its own private CA: the channel must use AGENT_HOME_CA like the voice client, not the system roots."""
    import shutil
    import ssl
    import subprocess

    openssl = shutil.which("openssl")
    assert openssl, "openssl is needed to make the test certificate"
    key, crt, ext = tmp_path / "k.pem", tmp_path / "ca.crt", tmp_path / "ext.cnf"
    ext.write_text("subjectAltName=IP:127.0.0.1\nbasicConstraints=critical,CA:TRUE\n")
    subprocess.run([openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", str(key), "-out", str(crt), "-days", "2",
                    "-subj", "/CN=household", "-addext", "subjectAltName=IP:127.0.0.1", "-addext", "basicConstraints=critical,CA:TRUE"],
                   check=True, capture_output=True)
    server_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_ctx.load_cert_chain(str(crt), str(key))

    from websockets.asyncio.server import serve as ws_serve
    got, ready = {}, threading.Event()

    async def handler(ws):
        await ws.send(json.dumps({"type": "device-command", "id": "1:0:ab:u", "kind": "offer", "payload": {}}))
        async for raw in ws:
            got.setdefault("frames", []).append(json.loads(raw))

    async def main():
        async with ws_serve(handler, "127.0.0.1", 0, ssl=server_ctx) as server:
            got["port"] = server.sockets[0].getsockname()[1]
            ready.set()
            await asyncio.Future()

    threading.Thread(target=lambda: asyncio.run(main()), daemon=True).start()
    assert ready.wait(5)
    monkeypatch.setenv("AGENT_HOME_CA", str(crt))
    handled, logged = [], []
    channel = home_channel.HomeChannel(FakeVoice(), lambda k, p: handled.append(k), log=logged.append,
                                       url=f"wss://127.0.0.1:{got['port']}/api/devices/me/events", heartbeat_s=0.2, backoff=0.2)
    channel.start()
    try:
        assert wait_for(lambda: any(f.get("type") == "ack" for f in got.get("frames", []))), f"never connected: {logged[:2]}"
    finally:
        channel.stop()
