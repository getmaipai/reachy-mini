"""HB5: hold() reads the present state over three 5 s GETs and copes with a daemon that answers 500.

``present_state`` used to call ``.json()`` on every response without ever looking at the
status line, so a daemon answering 500 with an HTML error page turned one hold into a raw
JSON decode error escaping the client. Each read now checks its status inside the same try
that already maps connection trouble to ``BodyLost``, so a bad status is reported the same
way the rest of this client reports a dead daemon.
"""

from __future__ import annotations

import json
import types

import numpy as np
import pytest
import requests
from maipai_bot_host.hal.errors import BodyLost
from reachy_mini.io.protocol import StopMoveCmd

from maipai_body.bodies.reachy_mini import client as mod

HEAD_POSE = {"x": 0.0, "y": 0.01, "z": 0.02, "roll": 0.0, "pitch": 0.03, "yaw": -0.04}
ANTENNAS = [0.05, -0.06]  # the daemon's read order is (left, right)
BODY_YAW = 0.07


class _Response:
    """One canned HTTP answer; ``json()`` fails the way requests' does on a non-JSON body."""

    def __init__(self, body: str, *, status: int = 200) -> None:
        self.body = body
        self.status_code = status

    def json(self):
        return json.loads(self.body)

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} server error", response=self)


def _client(monkeypatch, routes: dict[str, _Response]):
    """A client whose three state reads come from ``routes``, keyed by route name."""
    monkeypatch.setattr(mod.AudioConfigurator, "on_connect", lambda self: None)
    calls: list[tuple[str, float]] = []

    def fake_get(url, timeout=None):
        route = url.rsplit("/", 1)[-1]
        calls.append((route, timeout))
        return routes[route]

    monkeypatch.setattr(
        mod,
        "requests",
        types.SimpleNamespace(
            get=fake_get,
            HTTPError=requests.HTTPError,
            RequestException=requests.RequestException,
        ),
    )

    sent: list[object] = []
    sdk = types.SimpleNamespace(
        _daemon_http_url="http://192.0.2.1:8000/",
        client=types.SimpleNamespace(
            host="192.0.2.1", port=8000, disconnect=lambda: None, send_command=sent.append
        ),
        set_target=lambda **kwargs: sent.append(("set_target", kwargs)),
    )
    return mod.ReachyMiniClient(reachy=sdk), calls, sent


def _healthy_routes() -> dict[str, _Response]:
    return {
        "present_head_pose": _Response(json.dumps(HEAD_POSE)),
        "present_antenna_joint_positions": _Response(json.dumps(ANTENNAS)),
        "present_body_yaw": _Response(json.dumps(BODY_YAW)),
    }


def test_plan_hb5_hold_reads_state_with_five_second_gets(monkeypatch):
    body, calls, sent = _client(monkeypatch, _healthy_routes())

    body.hold()

    assert calls == [
        ("present_head_pose", 5),
        ("present_antenna_joint_positions", 5),
        ("present_body_yaw", 5),
    ]
    assert isinstance(sent[0], StopMoveCmd)  # cancel first, then re-issue what was read
    kind, target = sent[1]
    assert kind == "set_target"
    assert np.allclose(target["head"][:3, 3], [HEAD_POSE["x"], HEAD_POSE["y"], HEAD_POSE["z"]])
    # a write carries [right, left]; a read carries (left, right)
    assert target["antennas"] == [pytest.approx(ANTENNAS[1]), pytest.approx(ANTENNAS[0])]
    assert target["body_yaw"] == pytest.approx(BODY_YAW)


def test_plan_hb5_hold_survives_a_500(monkeypatch):
    routes = _healthy_routes()
    routes["present_head_pose"] = _Response("<html><body>daemon said no</body></html>", status=500)
    body, calls, sent = _client(monkeypatch, routes)

    with pytest.raises(BodyLost):
        body.hold()

    assert calls[0][0] == "present_head_pose"
    assert body._lost  # the run loop rebuilds the client instead of retrying a broken daemon


def test_plan_hb5_a_later_bad_status_still_marks_the_body_lost(monkeypatch):
    routes = _healthy_routes()
    routes["present_body_yaw"] = _Response("", status=503)
    body, _, sent = _client(monkeypatch, routes)

    with pytest.raises(BodyLost):
        body.hold()

    assert len(sent) == 1  # nothing was commanded after the failed read
    with pytest.raises(BodyLost):
        body.enable()


# The plan row names this test without the track prefix; both nodeids resolve to the same test.
test_hold_survives_a_500 = test_plan_hb5_hold_survives_a_500
