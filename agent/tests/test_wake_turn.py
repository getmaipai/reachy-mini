"""At the wake word the head turns toward the voice even when the daemon is slow to answer (it is busy lifting the head)."""
import asyncio
import json
import math
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import home_client


class Daemon(BaseHTTPRequestHandler):
    delay = 0.5

    def do_GET(self):
        time.sleep(self.delay)
        body = {"angle": math.radians(150), "speech_detected": False} if "doa" in self.path else \
            {"head_pose": {"yaw": 0.0, "pitch": 0.0, "roll": 0.0}}
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


class Body(home_client.BodyFeatures):
    def __init__(self):
        super().__init__(enabled=True)
        self.turns = []

    def send_turn(self, target, now, clear=False, lock=False):
        self.turns.append((target, lock))


def test_a_slow_daemon_still_gives_the_wake_turn(monkeypatch):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Daemon)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    monkeypatch.setattr(home_client, "DOA_URL", base + "/doa")
    monkeypatch.setattr(home_client, "FULL_STATE_URL", base + "/full")
    body = Body()
    asyncio.run(body.face_wake_voice())
    server.shutdown()
    assert len(body.turns) == 1 and body.turns[0][0] < -30 and body.turns[0][1] is True
