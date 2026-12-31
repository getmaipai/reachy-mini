"""Strokes on the head, read by the agent from a daemon stand-in over real HTTP, count as care and chirp."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest

import agent_service
import care_mood_unit
import head_pats

LEVEL = {"pitch": 0.0, "roll": 0.0}


@pytest.fixture
def daemon(monkeypatch):
    state = {"head_pose": dict(LEVEL), "target_head_pose": dict(LEVEL)}
    asked = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.path)
            body = json.dumps(state).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(agent_service, "API", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setitem(agent_service.AGENT_STATE, "asleep", False)
    yield state, asked
    server.shutdown()


def stroke(state, comp, pats, now, pitch=0.12):
    """Rest, press and let go; the verdict of the reading that saw the release."""
    seen = []
    for value in (0.0, pitch, 0.0):
        now[0] += 0.1
        state["head_pose"] = {"pitch": value, "roll": 0.0}
        seen.append(agent_service.head_pat_step(comp, pats, head_pats.PATH))
    return seen[-1]


def test_plan_p26_strokes_count_as_care_and_a_moving_or_talking_robot_hears_none(daemon, monkeypatch):
    state, asked = daemon
    care, chirps, now = [], [], [100.0]
    monkeypatch.setattr(care_mood_unit.DEFAULT, "care", care.append)
    comp = SimpleNamespace(handled=False, home=None, chirp=chirps.append)
    pats = head_pats.HeadPats(clock=lambda: now[0])

    assert stroke(state, comp, pats, now) is None          # one push is a bump
    assert stroke(state, comp, pats, now) == "content"
    assert care == ["pet"] and chirps == ["petted"]
    assert "with_target_head_pose=true" in asked[0]

    comp.home = SimpleNamespace(active=True)               # a conversation moves the head by itself
    assert [stroke(state, comp, pats, now) for _ in range(3)] == [None] * 3
    comp.home = None

    for i in range(12):                                    # the robot's own sweep trails its command
        now[0] += 0.1
        state["target_head_pose"] = {"pitch": 0.05 * i, "roll": 0.0}
        state["head_pose"] = {"pitch": 0.05 * max(i - 2, 0), "roll": 0.0}
        assert agent_service.head_pat_step(comp, pats, head_pats.PATH) is None

    monkeypatch.setitem(agent_service.AGENT_STATE, "asleep", True)
    reads = len(asked)
    assert stroke(state, comp, pats, now) is None and len(asked) == reads     # asleep, the head is not read
    assert care == ["pet"]
