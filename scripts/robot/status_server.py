"""Intent: serve the live Reachy build status page on 127.0.0.1 only and refresh its facts every 120 s.
Usage: python3 -I status_server.py <port> <state-dir> <repo> <push-script> <page.html>
Placement: repo tooling, run by the launchd job com.maipai.reachy-status. Read only: it never writes outside <state-dir>."""
import http.server, subprocess, sys, threading, time, pathlib, os

port, state, repo, push, page = int(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3], sys.argv[4], pathlib.Path(sys.argv[5])
state.mkdir(parents=True, exist_ok=True)

def loop():
    while True:
        try:
            subprocess.run(["bash", push], env={**os.environ, "STATUS_DIR": str(state), "STATUS_REPO": repo}, timeout=100, capture_output=True)
        except Exception:
            pass
        time.sleep(120)

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?")[0] == "/current.json":
            f, ct = state / "current.json", "application/json"
        else:
            f, ct = page, "text/html; charset=utf-8"
        try:
            b = f.read_bytes()
        except Exception:
            b, ct = b"{}", "application/json"
        self.send_response(200); self.send_header("Content-Type", ct); self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a):
        pass

threading.Thread(target=loop, daemon=True).start()
http.server.ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
