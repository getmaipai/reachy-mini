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


class FakeVoice:
    base = "http://192.0.2.20:8787"
    cookie = "session=abc"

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
        assert channel.last_id == "1:0:ab:uuid"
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
                                       url=f"ws://127.0.0.1:{got['port']}/api/devices/me/events", heartbeat_s=0.1, backoff=(0.1,))
    channel.start()
    try:
        assert wait_for(lambda: len(handled) == 2)
    finally:
        channel.stop()


def test_the_companion_opens_the_channel_and_an_offer_wakes_a_conversation(monkeypatch):
    """The real Companion method: Home's offer arrives on the channel, the agent wakes a Home session, and the command is acknowledged."""
    import agent_service

    got, ready = {}, threading.Event()
    serve([{"type": "device-command", "id": "7:0:ab:u", "kind": "offer", "payload": {"offer_id": "o1"}}], got, ready)
    assert ready.wait(5)

    class Home(FakeVoice):
        active = False
        woke = 0

        def wake(self, since=None):
            self.woke += 1

    companion = agent_service.Companion.__new__(agent_service.Companion)
    companion.home, companion.handling, companion.app_running, companion.last_talk = Home(), None, False, 0
    companion.stop_listener = lambda: None
    monkeypatch.setattr(home_channel, "channel_url", lambda base: f"ws://127.0.0.1:{got['port']}/api/devices/me/events")
    channel = companion.start_home_channel()
    try:
        assert wait_for(lambda: any(f.get("type") == "ack" for f in got.get("frames", [])))
        assert companion.home.woke == 1 and companion.app_running is True
    finally:
        channel.stop()


def test_the_real_home_voice_gives_the_channel_a_home_address(monkeypatch):
    """The agent's own HomeVoice must carry Home's address; a stand-in without it hid a crash loop on the robot (2026-12-18)."""
    monkeypatch.setenv("AGENT_HOME_URL", "https://192.0.2.10:3000/")
    import agent_service
    voice = agent_service.HomeVoice(queue.Queue())
    assert home_channel.HomeChannel(voice, lambda k, p: None, log=lambda *_: None).url == "wss://192.0.2.10:3000" + home_channel.PATH
