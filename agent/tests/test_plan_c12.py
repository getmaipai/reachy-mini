"""The 0.2 s daemon polls keep one connection open instead of opening one each time."""
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

import agent_service
import home_client


@pytest.fixture
def daemon():
    """A keep-alive daemon stand-in that counts the connections opened to it."""
    seen = {"connections": 0, "requests": 0, "drop_after": False}

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def setup(self):
            seen["connections"] += 1
            super().setup()

        def do_GET(self):
            seen["requests"] += 1
            body = b'{"ok": true}'
            self.send_response(404 if self.path == "/missing" else 200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            if seen["drop_after"]:
                self.close_connection = True          # hang up without saying so, as an idle timeout does

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    seen["url"] = f"http://127.0.0.1:{server.server_address[1]}"
    yield seen
    server.shutdown()
    server.server_close()


def test_plan_c12_fifty_polls_use_one_connection(daemon, monkeypatch):
    monkeypatch.setattr(agent_service, "API", daemon["url"])
    for _ in range(25):
        assert agent_service.get_json("/api/state/full") == {"ok": True}
        assert home_client._get_json(daemon["url"] + "/api/state/doa") == {"ok": True}
    # one per process on the robot; the two readers share one here because they run in one test process
    assert daemon["requests"] == 50 and daemon["connections"] == 1


def test_plan_c12_a_connection_the_daemon_dropped_is_replaced_unseen(daemon):
    daemon["drop_after"] = True
    for _ in range(3):
        assert home_client._get_json(daemon["url"] + "/api/state/doa") == {"ok": True}
    assert daemon["requests"] == 3


def test_plan_c12_failures_stay_oserrors(daemon):
    with pytest.raises(OSError):
        home_client._get_json(daemon["url"] + "/missing")
    with pytest.raises(OSError):
        home_client._get_json("http://127.0.0.1:1/api/state/doa")
