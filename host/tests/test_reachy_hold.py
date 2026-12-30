"""HB5: ``hold`` reads the present state over three 5 s GETs, checks each status line, and
copes with a daemon that answers 500.

The client used to call ``.json()`` on every response without looking at the status, so a
daemon answering 500 with an HTML error page turned one hold into a raw JSON decode error
escaping the client. Each read now checks its status inside the same try that already maps
connection trouble to ``BodyLost``, so a bad status is reported the way the rest of this
client reports a dead daemon.

Every test drives the real client against a stubbed HTTP layer: the module's own
``requests.get`` is replaced, nothing else about ``ReachyMiniClient.hold`` is faked. The
later tests put the motion worker, the motor gate and the expression engine in front of it,
which is how the app wires them.
"""

from __future__ import annotations

import json
import types

import numpy as np
import pytest
import requests
from maipai_bot_host.expression.engine import ExpressionEngine
from maipai_bot_host.expression.suppression import SuppressionContext
from maipai_bot_host.hal.errors import BodyLost
from reachy_mini.io.protocol import StopMoveCmd

from maipai_body.bodies.reachy_mini import client as mod
from maipai_body.bodies.reachy_mini.motors import MotorGate
from maipai_body.bodies.reachy_mini.profile import REACHY_MINI_PROFILE
from maipai_body.expression.motion_worker import MotionLayer, MotionWorker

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


def _healthy_routes() -> dict[str, _Response]:
    return {
        "present_head_pose": _Response(json.dumps(HEAD_POSE)),
        "present_antenna_joint_positions": _Response(json.dumps(ANTENNAS)),
        "present_body_yaw": _Response(json.dumps(BODY_YAW)),
    }


def _sdk(sent: list[object]):
    return types.SimpleNamespace(
        _daemon_http_url="http://192.0.2.1:8000/",
        client=types.SimpleNamespace(
            host="192.0.2.1", port=8000, disconnect=lambda: None, send_command=sent.append
        ),
        set_target=lambda **kwargs: sent.append(("set_target", kwargs)),
        goto_target=lambda **kwargs: sent.append(("goto_target", kwargs)),
        enable_motors=lambda: sent.append("enable_motors"),
    )


def _client(monkeypatch, routes: dict[str, _Response]):
    """A real client whose HTTP answers come from ``routes``, keyed by route name."""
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
    return mod.ReachyMiniClient(reachy=_sdk(sent)), calls, sent


class _Bus:
    """The motor bus behind the gate: enabled, idle, no voltage reading."""

    def __init__(self) -> None:
        self.modes: list[str] = []

    def motor_mode(self) -> str:
        return "enabled"

    def set_motor_mode(self, mode: str) -> None:
        self.modes.append(mode)

    def move_running(self) -> bool:
        return False

    def bus_voltage_v(self) -> float | None:
        return None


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

    assert len(sent) == 1  # only the stop command went out before the failed read
    with pytest.raises(BodyLost):
        body.enable()


def test_plan_hb5_present_state_reports_the_read_pose_and_angles(monkeypatch):
    body, _, _ = _client(monkeypatch, _healthy_routes())

    present = body.present_state()

    assert present.pose.yaw == pytest.approx(HEAD_POSE["yaw"])
    assert present.antennas.left == pytest.approx(ANTENNAS[0])
    assert present.antennas.right == pytest.approx(ANTENNAS[1])
    assert present.body_yaw == pytest.approx(BODY_YAW)


def test_plan_hb5_the_stop_primitive_holds_through_the_motion_worker(monkeypatch):
    """The engine's stop path reaches ``hold`` through the worker; a 500 must surface there."""
    routes = _healthy_routes()
    body, _, sent = _client(monkeypatch, routes)
    worker = MotionWorker(body, REACHY_MINI_PROFILE, threaded=False)
    worker.submit_sequence(MotionLayer.EXPRESSION, [(worker.last_target, 0.0)])

    worker.stop()

    assert isinstance(sent[0], StopMoveCmd)
    kind, target = sent[1]
    assert kind == "set_target"
    assert target["body_yaw"] == pytest.approx(BODY_YAW)

    routes["present_head_pose"] = _Response("<html>no</html>", status=500)
    with pytest.raises(BodyLost):
        worker.stop()


def test_plan_hb5_a_hold_behind_the_motor_gate_still_stops(monkeypatch):
    """The app wraps the client in the gate; a stop reaches the client through it."""
    routes = _healthy_routes()
    body, _, sent = _client(monkeypatch, routes)
    gate = MotorGate(body, _Bus(), start_in_sleep_pose=False)

    gate.hold()

    assert isinstance(sent[0], StopMoveCmd)
    kind, target = sent[1]
    assert kind == "set_target"
    assert np.allclose(target["head"][:3, 3], [HEAD_POSE["x"], HEAD_POSE["y"], HEAD_POSE["z"]])
    # a stop is never gated, so nothing was dropped and the gate holds no commanded pose yet
    assert gate.dropped_targets == 0
    assert gate.commanded is None


def test_plan_hb5_a_held_body_still_reaches_hold_through_the_engine(monkeypatch):
    """MOVE-CARRY-01 suppresses every primitive but stop, so a carried body still holds."""
    routes = _healthy_routes()
    body, _, sent = _client(monkeypatch, routes)
    engine = ExpressionEngine(body, REACHY_MINI_PROFILE, threaded=False)
    context = SuppressionContext(held=True)

    outcome = engine.render_primitive("stop", context)

    assert outcome.rendered is True and outcome.rendered_primitive == "stop"
    assert isinstance(sent[0], StopMoveCmd)
    assert sent[1][0] == "set_target"

    routes["present_head_pose"] = _Response("<html>no</html>", status=500)
    with pytest.raises(BodyLost):
        engine.render_primitive("stop", context)
