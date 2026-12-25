"""Route Home calls through the roles leased to this robot: the shared `maipai_bot_host.link.role_ports` with this robot's route table."""
import json
import urllib.request
from pathlib import Path

from maipai_bot_host.link import role_ports as _ports

TABLE = Path(__file__).with_name("data") / "robot-network.json"
STATE = Path.home() / "maipai-agent" / "hub-endpoints.json"
_routes = json.loads(TABLE.read_text())["routes"]


def role_for(method, path):
    return _ports.role_for(method, path, _routes)


def _session_headers(control):
    """The session cookie the gateway wants on the hub-endpoints call: this robot's token traded for a session at Home."""
    import home_pair   # home_pair imports this module, so the import waits until a refresh needs it
    return {"Cookie": home_pair.session_cookie(control, home_pair.read_token())}


class HomePorts(_ports.HubPorts):
    def __init__(self, configured, opener=urllib.request.urlopen, state_path=None, auth_headers=None):
        control = configured.rstrip("/")
        super().__init__(configured, _routes, state_path or STATE, opener, auth_headers or (lambda: _session_headers(control)))
