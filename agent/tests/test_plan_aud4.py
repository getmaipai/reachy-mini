"""The daemon's tracked face is read in one place, daemon_link.read_face."""
import pathlib

import daemon_link
import home_body

AGENT = pathlib.Path(__file__).resolve().parents[1]


def test_plan_aud4_only_daemon_link_names_the_face_route():
    named = [p.name for p in AGENT.glob("*.py") if "/api/media/tracking/face" in p.read_text()]
    assert named == ["daemon_link.py"]


def test_plan_aud4_the_body_and_client_reader_is_the_shared_one(monkeypatch):
    asked = []
    monkeypatch.setattr(daemon_link, "get_json", lambda url, timeout: asked.append((url, timeout)) or {"face_target": {"detected": True, "x": 0.5, "y": -0.5}})
    assert tuple(home_body.face_target()) == (0.5, -0.5)
    assert asked == [(daemon_link.url() + daemon_link.FACE_ROUTE, 1.0)]
