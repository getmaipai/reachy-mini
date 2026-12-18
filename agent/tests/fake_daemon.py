"""A tiny stand-in for Pollen's daemon API on 127.0.0.1, for kit tests."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

DEFAULT = {
    "/api/state/full": {"control_mode": "disabled", "head_pose": {"pitch": 0.537, "z": -0.0457}},
    "/api/volume/current": {"volume": 100},
    "/api/apps/current-app-status": None,
}


def start(routes=None):
    """Start the fake on a free port; return (server, base_url). Stop it with server.shutdown()."""
    table = dict(DEFAULT, **(routes or {}))
    posted = []
    records = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            key = self.path if self.path in table else self.path.split("?")[0]      # a route answers with or without its query
            if key in table:
                answer = table[key]
                body = json.dumps(answer() if callable(answer) else answer).encode()
                self.send_response(200)
            else:
                body = b"{}"
                self.send_response(404)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            try:
                body = json.loads(raw.decode()) if raw else None
            except (ValueError, UnicodeDecodeError):
                body = None
            posted.append(self.path)
            records.append({"t": time.time(), "path": self.path, "body": body})
            self.send_response(200)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"{}")

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.table = table            # a test may change an answer while the server runs
    server.posted = posted
    server.records = records
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, "http://127.0.0.1:%d" % server.server_address[1]
