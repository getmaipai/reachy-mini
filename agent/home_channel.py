"""The command channel a robot opens to MaiPai Home: /api/devices/me/events.

Home pushes typed commands here (an offer to say something, a setting change, a volume change). The robot
acknowledges each one, answers Home's heartbeat, and hands the command to the agent. It reconnects with a
growing wait, and tells Home the id of the last command it handled so nothing is sent twice. Home keeps a
command until it is acknowledged, so a robot that was off hears it when it comes back.
"""
import asyncio
import json
import threading
import time

PATH = "/api/devices/me/events"
HEARTBEAT_S = 20.0
BACKOFF_S = (2.0, 5.0, 15.0, 30.0)   # starting values, unmeasured


def channel_url(base):
    """The channel socket behind Home's address: http becomes ws, https becomes wss."""
    scheme, _, rest = base.rstrip("/").partition("://")
    return {"http": "ws", "https": "wss"}.get(scheme.lower(), scheme.lower()) + "://" + rest.split("/", 1)[0] + PATH


def channel_for(ports):
    return channel_url(ports.base_for("control"))


class ChannelSession:
    """The channel's own sign-in. The voice client signs in inside its own process (home_client.py), so the agent process
    cannot borrow that cookie: it trades the saved device token for its own, the same way."""

    def __init__(self, base=None):
        import home_pair
        self._pair = home_pair
        import home_ports
        self.base = (base or home_pair.home_url()).rstrip("/")
        self.ports = home_ports.HomePorts(self.base)   # the channel and the reporter pick their role's port from it
        self.cookie = None

    def sign_in(self):
        self.cookie = self._pair.session_cookie(self.base, self._pair.read_token())
        return self.cookie


class HomeChannel:
    def __init__(self, voice, on_command, log=print, url=None, heartbeat_s=HEARTBEAT_S, backoff=BACKOFF_S):
        self.voice = voice
        self.on_command = on_command
        self.log = log
        self.url = url or channel_for(voice.ports)
        self.heartbeat_s = heartbeat_s
        self.backoff = backoff
        self.last_id = None
        self.connected = False
        self._stop = threading.Event()
        self._loop = None

    def start(self):
        threading.Thread(target=self._thread, daemon=True, name="home-channel").start()

    def stop(self):
        self._stop.set()
        loop = self._loop
        if loop is not None:
            loop.call_soon_threadsafe(lambda: [t.cancel() for t in asyncio.all_tasks(loop)])

    def _thread(self):
        self._loop = asyncio.new_event_loop()
        try:
            self._loop.run_until_complete(self.run())
        except asyncio.CancelledError:
            pass
        finally:
            self._loop.close()

    async def run(self):
        from websockets.asyncio.client import connect
        import home_pair
        failures = 0
        while not self._stop.is_set():
            try:
                cookie = self.voice.cookie or await asyncio.to_thread(self.voice.sign_in)
                headers = {"Cookie": cookie, "Origin": self.voice.ports.base_for("control")}
                if self.last_id:
                    headers["Last-Event-ID"] = self.last_id
                trust = home_pair.ssl_context() if self.url.startswith("wss:") else None     # the household certificate, as the voice client does
                async with connect(self.url, additional_headers=headers, open_timeout=10, **({"ssl": trust} if trust else {})) as ws:
                    failures = 0
                    self.connected = True
                    await self.serve(ws)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.log(f"Home channel: {exc}")
                if "401" in str(exc) or "403" in str(exc):
                    self.voice.cookie = None        # the sign-in ran out: sign in again
            finally:
                self.connected = False
            if self._stop.is_set():
                return
            await asyncio.sleep(self.backoff[min(failures, len(self.backoff) - 1)])
            failures += 1

    async def serve(self, ws):
        beat = asyncio.create_task(self.heartbeats(ws))
        try:
            async for raw in ws:
                await self.handle(ws, raw)
        finally:
            beat.cancel()

    async def heartbeats(self, ws):
        while True:
            await ws.send(json.dumps({"type": "heartbeat", "device_time": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())}))
            await asyncio.sleep(self.heartbeat_s)

    async def handle(self, ws, raw):
        try:
            message = json.loads(raw)
        except (TypeError, ValueError):
            return
        if not isinstance(message, dict) or message.get("type") != "device-command":
            return
        command_id = message.get("id")
        if not isinstance(command_id, str):
            return
        answer = None
        try:
            answer = await asyncio.to_thread(self.on_command, str(message.get("kind", "")), message.get("payload") or {})
        except Exception as exc:        # a command the agent cannot use never closes the channel
            self.log(f"Home channel: command {message.get('kind')} failed: {exc}")
        ack = {"type": "ack", "id": command_id}
        if isinstance(answer, dict):    # a spoken command says what happened: `said` or `refused:<reason>`
            if isinstance(answer.get("result"), str):
                ack["result"] = answer["result"][:40]
            for key in ("heard_by_someone", "self_voice", "replay_suspect"):
                if isinstance(answer.get(key), bool):
                    ack[key] = answer[key]
        await ws.send(json.dumps(ack))
        self.last_id = command_id
