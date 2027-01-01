"""The link to Pollen's daemon on this robot: where it answers, where its Pythons are, and reads that keep one connection open.

The agent asks the daemon where the head, antennas and voice are up to every 0.2 s; a new connection for each of those costs
processor time, and so heat. Standard library only, so every kit process can import it.
"""
import http.client
import io
import json
import os
import threading
import urllib.error
import urllib.parse

DAEMON_VENV = "/venvs/mini_daemon"      # Pollen's daemon
APPS_VENV = "/venvs/apps_venv"          # Pollen's apps: the one with the camera library


def url():
    """The daemon's address. AGENT_API points a test at a stand-in."""
    return os.environ.get("AGENT_API", "").strip().rstrip("/") or "http://127.0.0.1:8000"


def apps_python():
    """The apps' Python. AGENT_REACHY_PYTHON overrides it."""
    return os.environ.get("AGENT_REACHY_PYTHON", "").strip() or APPS_VENV + "/bin/python"


KEEP = 4                     # idle connections kept per daemon address; two reads at once need two
_IDLE = {}                   # (host, port) -> open connections nobody is using
_LOCK = threading.Lock()


def get_json(url, timeout):
    """GET one daemon route and parse the answer. Failures are OSError (as urllib raised them) or ValueError (not JSON)."""
    parts = urllib.parse.urlsplit(url)
    key = (parts.hostname, parts.port or 80)
    path = parts.path + (f"?{parts.query}" if parts.query else "")
    while True:
        with _LOCK:
            conn = _IDLE[key].pop() if _IDLE.get(key) else None
        reused = conn is not None
        conn = conn or http.client.HTTPConnection(*key)
        conn.timeout = timeout
        if conn.sock is not None:
            conn.sock.settimeout(timeout)
        try:
            conn.request("GET", path)
            response = conn.getresponse()
            body = response.read()
        except (OSError, http.client.HTTPException) as ex:
            conn.close()
            if reused and isinstance(ex, (ConnectionError, http.client.BadStatusLine)):
                continue     # the daemon closed the idle connection: ask again on a fresh one. A read is safe to repeat.
            if isinstance(ex, OSError):
                raise
            raise urllib.error.URLError(ex) from ex
        break
    with _LOCK:
        idle = _IDLE.setdefault(key, [])
        if len(idle) < KEEP:
            idle.append(conn)          # a connection the daemon asked to close reopens by itself at its next request
        else:
            conn.close()
    if not 200 <= response.status < 300:
        raise urllib.error.HTTPError(url, response.status, response.reason, response.headers, io.BytesIO(body))
    return json.loads(body)


FACE_ROUTE = "/api/media/tracking/face"     # the daemon's own face follower: where the one tracked face is


def read_face(get=None):
    """The one read of the daemon's tracked face: its face_target dict. `get(url)` is the caller's reader with its own timeout."""
    return (get or (lambda address: get_json(address, 1.0)))(url() + FACE_ROUTE)["face_target"]
