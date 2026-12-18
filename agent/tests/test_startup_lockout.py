"""In a MaiPai mode the daemon never starts Pollen's chat app, and the kit wakes from an antenna touch itself."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import agent_service
import startup_lockout


class Daemon(BaseHTTPRequestHandler):
    startup = "reachy_mini_conversation_app"
    puts = []

    def do_GET(self):
        body = json.dumps({"startup_app": Daemon.startup}).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)

    def do_PUT(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Daemon.puts.append(body)
        Daemon.startup = body["startup_app"]
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def log_message(self, *args):
        pass


def test_the_real_lockout_clears_the_startup_app_on_a_real_daemon_api(monkeypatch):
    Daemon.startup, Daemon.puts = "reachy_mini_conversation_app", []
    server = HTTPServer(("127.0.0.1", 0), Daemon)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(agent_service, "API", f"http://127.0.0.1:{server.server_port}")
    lines = []
    monkeypatch.setattr(agent_service, "log", lines.append)
    try:
        assert agent_service.lock_out_stock_startup() is True
        assert Daemon.startup is None and Daemon.puts == [{"startup_app": None}]
        assert agent_service.lock_out_stock_startup() is False      # already clear: no second write
        assert len(Daemon.puts) == 1
    finally:
        server.shutdown()
    assert any("startup app" in line for line in lines)


def test_a_failing_daemon_never_raises():
    def boom():
        raise OSError("daemon down")
    lines = []
    assert startup_lockout.lock_out(boom, lambda body: None, lines.append) is False
    assert "could not clear" in lines[0]


class Clock:
    now = 100.0

    def __call__(self):
        return self.now


def detector():
    clock = Clock()
    return startup_lockout.TouchDetector(clock), clock


REST = (-0.17, 0.19)
PUSHED = (0.30, 0.19)


def test_a_push_on_a_sleeping_robot_is_a_touch_once():
    det, _ = detector()
    assert det.update(REST, True) is False
    assert det.update(PUSHED, True) is False         # one reading is not enough
    assert det.update(PUSHED, True) is True
    assert det.update(PUSHED, True) is False         # held: not again
    assert det.update(REST, True) is False
    assert det.update(PUSHED, True) is False
    assert det.update(PUSHED, True) is True          # released and pushed again


def test_our_own_wake_lift_is_never_a_touch():
    det, clock = detector()
    det.update(REST, True)
    det.quiet()                                       # the kit just sent wake_up
    for _ in range(10):
        assert det.update(PUSHED, True) is False
    clock.now += 21
    assert det.update(REST, True) is False            # a fresh rest reference after the quiet time
    assert det.update(PUSHED, True) is False
    assert det.update(PUSHED, True) is True


def test_an_awake_robot_ignores_antenna_pushes():
    det, _ = detector()
    det.update(REST, False)
    assert det.update(PUSHED, False) is False
    assert det.update(PUSHED, False) is False


def test_slow_drift_moves_the_rest_not_a_touch():
    det, _ = detector()
    det.update(REST, True)
    for step in range(1, 30):
        assert det.update((REST[0] + step * 0.01, REST[1]), True) is False
