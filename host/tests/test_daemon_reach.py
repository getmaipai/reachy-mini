"""Reaching the robot's daemon by name, without the SDK or its lock."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from maipai_body.bodies.reachy_mini import daemon_reach


class _Daemon(BaseHTTPRequestHandler):
    def do_GET(self):
        body = {"/api/daemon/status": {"version": "1.16.0", "state": "running"}, "/api/state/full": {"control_mode": "disabled"}}.get(self.path)
        self.send_response(200 if body else 404)
        data = json.dumps(body or {}).encode()
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


@pytest.fixture
def daemon():
    server = HTTPServer(("127.0.0.1", 0), _Daemon)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_address[1]
    server.shutdown()


def test_reads_version_and_state(daemon):
    reading = daemon_reach.read_daemon("127.0.0.1", daemon)
    assert (reading.version, reading.state, reading.control_mode) == ("1.16.0", "running", "disabled")
    assert reading.state_read_ms < 200


def test_unreachable_says_what_to_do():
    with pytest.raises(daemon_reach.DaemonUnreachable) as err:
        daemon_reach.read_daemon("127.0.0.1", 9, timeout=1)
    assert "MAIPAI_REACHY_ADMIN_ADDRESSES" in str(err.value)


def test_host_comes_from_the_environment(monkeypatch):
    monkeypatch.delenv("MAIPAI_REACHY_DAEMON_HOST", raising=False)
    assert daemon_reach.daemon_host() == "reachy-mini.local"
    monkeypatch.setenv("MAIPAI_REACHY_DAEMON_HOST", "robot.example.com")
    assert daemon_reach.daemon_host() == "robot.example.com"
