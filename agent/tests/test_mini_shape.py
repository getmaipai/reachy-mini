"""The Local Mini request shaper keeps a small model from looping on its own earlier answer."""

import importlib.util
import json
import pathlib
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SPEC = importlib.util.spec_from_file_location(
    "mini_shape", pathlib.Path(__file__).resolve().parents[1] / "route-a" / "mini_shape.py"
)
mini_shape = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mini_shape)


def test_plan_jw12_non_object_body_is_forwarded():
    """A body that is valid JSON but not an object reaches the model server untouched."""
    for raw in ('["hello"]', '"just text"', "42", "true", "null"):
        assert mini_shape.shape(json.loads(raw)) == json.loads(raw), raw


def test_plan_jw12_a_list_body_survives_the_proxy_end_to_end():
    """do_POST forwards a list body without raising past the ValueError guard."""
    seen = []

    class Upstream(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.0"

        def do_POST(self):
            seen.append(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
            payload = json.dumps({"ok": True}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *args):
            pass

    upstream = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
    upstream_port = upstream.server_address[1]
    threading.Thread(target=upstream.serve_forever, daemon=True).start()

    box = {}
    real_server = mini_shape.ThreadingHTTPServer

    def make_server(address, handler):
        box["server"] = real_server(address, handler)
        return box["server"]

    mini_shape.ThreadingHTTPServer = make_server
    try:
        threading.Thread(target=mini_shape.serve, args=(0, f"http://127.0.0.1:{upstream_port}"), daemon=True).start()
        port = None
        for _ in range(100):
            server = box.get("server")
            if server is not None:
                port = server.server_address[1]
                break
            threading.Event().wait(0.05)
        assert port, "the proxy never started listening"

        body = json.dumps(["one", "two"]).encode()
        req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", body, {"Content-Type": "application/json"})
        reply = json.loads(urllib.request.urlopen(req, timeout=10).read())
        server.shutdown()
        server.server_close()
    finally:
        mini_shape.ThreadingHTTPServer = real_server

    upstream.shutdown()
    upstream.server_close()

    assert reply == {"ok": True}
    assert json.loads(seen[-1]) == ["one", "two"]
