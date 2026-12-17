"""The body agent: a small HTTP API on the robot that the host on the brain computer can call (Slice 14).

Pollen's daemon (port 8000) already moves the head, plays sounds and reports state, so the agent adds only what it lacks:
``look`` (the eyes), ``clip`` (a canned clip), ``wake-events`` and ``health``. Only addresses in ``allowed_sources`` may call it.
Standard library only; every callable is injected so tests need no robot.
"""
import json
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DEFAULT_PORT = int(os.environ.get("MAIPAI_AGENT_PORT", "8780"))
MAX_BODY = 1024
RING = 64
NAME = re.compile(r"^[a-z0-9.-]{1,40}$")


def rss_mb():
    try:
        with open("/proc/self/status") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return round(int(line.split()[1]) / 1024, 1)
    except (OSError, ValueError, IndexError):
        pass
    return 0


class Agent:
    def __init__(self, set_look, play_clip, health, allowed_sources):
        self.set_look, self.play_clip, self._health = set_look, play_clip, health
        self.allowed = set(allowed_sources)
        self._events = []
        self._n = 0
        self._lock = threading.Lock()

    def record_wake(self):
        with self._lock:
            self._n += 1
            self._events.append({"n": self._n, "at": time.monotonic()})
            del self._events[:-RING]

    def handle(self, client_ip, method, path, body=b""):
        """Return (status, dict). Never raises."""
        try:
            return self._handle(client_ip, method, path, body)
        except Exception as ex:  # a bad call must never stop the agent
            return 500, {"error": f"The agent hit an error ({type(ex).__name__}). Check agent.log on the robot and try again."}

    def _handle(self, ip, method, path, body):
        if ip not in self.allowed:
            return 403, {"error": f"{ip} may not call the robot agent. Set MAIPAI_REACHY_HUB_ADDRESS to the brain computer's address and deploy again."}
        route, _, query = path.partition("?")
        if len(body) > MAX_BODY:
            return 413, {"error": "The request body is over 1024 bytes. Send only the name."}
        if method == "GET" and route == "/health":
            return 200, dict(self._health(), rss_mb=rss_mb())
        if method == "GET" and route == "/wake-events":
            since = 0
            for part in query.split("&"):
                if part.startswith("since="):
                    try:
                        since = int(part[6:])
                    except ValueError:
                        return 400, {"error": "since must be a whole number."}
            with self._lock:
                events = [e for e in self._events if e["n"] > since]
                return 200, {"events": events, "next": self._n}
        if method == "POST" and route in ("/look", "/clip"):
            try:
                name = json.loads(body or b"{}").get("name", "")
            except (ValueError, AttributeError):
                return 400, {"error": "The body must be JSON like {\"name\": \"happy\"}."}
            if not isinstance(name, str) or not NAME.match(name):
                return 400, {"error": "The name must be 1 to 40 characters: lowercase letters, digits, dots and dashes."}
            ok = (self.set_look if route == "/look" else self.play_clip)(name)
            return (200, {"ok": True}) if ok else (409, {"ok": False, "error": f"'{name}' could not be done now (unknown name, or the eyes board is absent)."})
        return 404, {"error": "Unknown route. Use GET /health, GET /wake-events, POST /look or POST /clip."}


def make_server(agent, host="0.0.0.0", port=DEFAULT_PORT):
    class Handler(BaseHTTPRequestHandler):
        def _go(self, method):
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(min(n, MAX_BODY + 1)) if n else b""
            status, payload = agent.handle(self.client_address[0], method, self.path, body)
            data = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            self._go("GET")

        def do_POST(self):
            self._go("POST")

        def log_message(self, *args):
            pass

    return ThreadingHTTPServer((host, port), Handler)
