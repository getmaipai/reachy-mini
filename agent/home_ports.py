"""Route Home calls through the roles leased to this robot."""
import json
import os
import re
import socket
import urllib.error
import urllib.request
import threading
from pathlib import Path
from urllib.parse import urlsplit

TABLE = Path(__file__).with_name("data") / "robot-network.json"
STATE = Path.home() / "maipai-agent" / "hub-endpoints.json"
_routes = json.loads(TABLE.read_text())["routes"]


def role_for(method, path):
    path = urlsplit(path).path
    for route in _routes:
        pattern = route["path"]
        pattern = re.sub(r":\w+", r"[^/]+", pattern)
        if route["method"] == method.upper() and re.fullmatch(pattern, path):
            return {"mic": "voice", "speaker": "voice", "camera": "vision"}.get(route["grant"], "control")
    return "control"


class HomePorts:
    def __init__(self, configured, opener=urllib.request.urlopen, state_path=None):
        self.configured = configured.rstrip("/")
        parsed = urlsplit(self.configured)
        try:
            self.leased = 62900 <= parsed.port <= 62999
        except TypeError:
            self.leased = False
        self.host = parsed.hostname or ""
        self.scheme = parsed.scheme or "http"
        self.control = self.configured
        self.opener = opener
        self.state_path = Path(state_path) if state_path else STATE
        self.ports = {}
        self.lock = threading.RLock()
        if self.leased:
            self.refresh_if_cached()

    def refresh_if_cached(self):
        try:
            data = json.loads(self.state_path.read_text())
            if data.get("control") == self.control:
                self.ports = data.get("ports", {})
        except (OSError, ValueError, AttributeError):
            pass

    def refresh(self):
        request = urllib.request.Request(self.control + "/api/devices/me/hub-endpoints")
        with self.opener(request, timeout=8) as response:
            data = json.loads(response.read().decode())
        entries = data.get("endpoints", []) if isinstance(data, dict) else []
        ports = {}
        for item in entries:
            if isinstance(item, dict):
                ports.update(item.get("ports", {}))
        if isinstance(data, dict):
            ports.update(data.get("ports", {}))
        self.ports = ports
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(json.dumps({"control": self.control, "ports": ports}))

    def base_for(self, role):
        if not self.leased or role == "control":
            return self.control
        port = self.ports.get(role)
        if port is None:
            self.refresh()
            port = self.ports.get(role)
        if port is None:
            raise RuntimeError(f"Home did not provide a {role} port; check the robot's leased endpoints and retry")
        return f"{self.scheme}://{self.host}:{int(port)}"

    def base_for_known(self, role):
        """Return a cached endpoint without doing network I/O during startup."""
        if not self.leased or role == "control":
            return self.control
        port = self.ports.get(role)
        return f"{self.scheme}://{self.host}:{int(port)}" if port is not None else self.control

    def url_for(self, method, path):
        return self.base_for(role_for(method, path)) + path

    def origin_for(self, method, path):
        return self.base_for(role_for(method, path))

    def request(self, request, **kwargs):
        original = request.full_url
        try:
            return self.opener(request, **kwargs)
        except (urllib.error.URLError, ConnectionError, socket.error) as exc:
            if not self.leased:
                raise
            self.refresh()
            parsed = urlsplit(original)
            path = parsed.path
            target = self.base_for(role_for(request.get_method(), path))
            request.full_url = target + path + (("?" + parsed.query) if parsed.query else "")
            request.headers["Origin"] = target
            return self.opener(request, **kwargs)

    def open_role(self, method, path, **kwargs):
        role = role_for(method, path)
        target = self.base_for(role)
        request = urllib.request.Request(target + path, method=method, headers={"Origin": target})
        try:
            return self.opener(request, **kwargs)
        except (urllib.error.URLError, ConnectionError, socket.error):
            if not self.leased:
                raise
            with self.lock:
                self.refresh()
            target = self.base_for(role)
            request.full_url = target + path
            request.headers["Origin"] = target
            return self.opener(request, **kwargs)

    def open(self, request, **kwargs):
        return self.request(request, **kwargs)
