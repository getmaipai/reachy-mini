"""Every daemon route the host calls exists in the OpenAPI schema recorded from the robot at 1.16.0 (CR-1)."""
import json
import pathlib
import re

HOST = pathlib.Path(__file__).resolve().parents[1]
FIXTURES = HOST / "maipai_body" / "bodies" / "reachy_mini" / "fixtures"


def test_fixture_is_the_robots_version():
    assert json.loads((FIXTURES / "daemon_status.json").read_text())["version"] == "1.16.0"


def test_client_routes_exist_in_the_recorded_schema():
    paths = set(json.loads((FIXTURES / "openapi.json").read_text())["paths"])
    used = set()
    for name in ("client.py", "motors.py", "daemon_reach.py"):
        text = (HOST / "maipai_body" / "bodies" / "reachy_mini" / name).read_text()
        used |= set(re.findall(r'["\'](/api/[A-Za-z0-9_/{}-]+)["\']', text)) | set(re.findall(r'\}(/api/[A-Za-z0-9_/-]+)', text))
    used = {p for p in used if "/ws/" not in p}  # websockets are not in OpenAPI
    def known(p):  # an exact route, a templated one, or the front of a route the code finishes with a name
        return p in paths or any(re.fullmatch(re.sub(r"\{[^}]+\}", "[^/]+", s), p) for s in paths) or (p.endswith("/") and any(s.startswith(p) for s in paths))
    missing = sorted(p for p in used if not known(p))
    assert not missing, "routes missing from the 1.16.0 schema: %s" % missing
