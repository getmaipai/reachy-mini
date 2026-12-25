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


class HomePorts(_ports.HubPorts):
    def __init__(self, configured, opener=urllib.request.urlopen, state_path=None):
        super().__init__(configured, _routes, state_path or STATE, opener)
