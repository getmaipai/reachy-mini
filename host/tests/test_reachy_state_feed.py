"""Closing the state feed on purpose is not a lost connection.

The motion worker closes its feed thread's websocket every time it stops, and teach()
closes the feed after each recorded move (``moves/teach.py``, ``expression/motion_worker.py``).
A close that marked the body lost would make every later call raise BodyLost until a fresh
client was built, so the client has to remember which socket it closed itself.
"""

from __future__ import annotations

import json
import types

import pytest
from maipai_bot_host.hal.errors import BodyLost
from websockets.exceptions import ConnectionClosed

from maipai_body.bodies.reachy_mini import client as mod


def _state(yaw: float) -> str:
    return json.dumps(
        {"head_pose": None, "antennas_position": None, "body_yaw": yaw, "doa": None}
    )


class _Ws:
    """One websocket whose first recv drains cleanly and whose second raises."""

    def __init__(self) -> None:
        self.messages = [_state(0.1), _state(0.2)]
        self.closed = False

    def recv(self, timeout=None):
        if self.messages:
            return self.messages.pop(0)
        raise TimeoutError("nothing queued")

    def close(self):
        self.closed = True


def _client(monkeypatch, ws) -> mod.ReachyMiniClient:
    monkeypatch.setattr(mod.AudioConfigurator, "on_connect", lambda self: None)
    monkeypatch.setattr(mod, "ws_connect", lambda url, open_timeout: ws)
    sdk = types.SimpleNamespace(
        client=types.SimpleNamespace(host="192.0.2.1", port=8000, disconnect=lambda: None),
        enable_motors=lambda: None,
    )
    return mod.ReachyMiniClient(reachy=sdk)


def test_plan_hb4_close_does_not_mark_the_body_lost(monkeypatch):
    ws = _Ws()
    body = _client(monkeypatch, ws)
    feed = body.state_feed(frequency=10.0)
    frame = next(feed)
    assert frame.body_yaw == 0.2

    feed.close()

    assert ws.closed, "close() never reached the websocket"
    assert body._lost is False, "a deliberate close marked the body lost"

    # The client still answers calls after the feed closed on purpose.
    body.enable()

    # A socket that dies on its own afterwards is still a lost connection.
    class Dead(_Ws):
        def recv(self, timeout=None):
            raise ConnectionClosed(None, None)

    other = Dead()
    body2 = _client(monkeypatch, other)
    feed2 = body2.state_feed(frequency=10.0)
    with pytest.raises(BodyLost):
        next(feed2)
    assert body2._lost is True


def test_close_does_not_mark_the_body_lost(monkeypatch):
    """The plan row's own name for the same behavior."""
    test_plan_hb4_close_does_not_mark_the_body_lost(monkeypatch)


def test_plan_hb4_a_closed_feed_survives_the_socket_it_closed(monkeypatch):
    """websockets' own close() swallows ConnectionClosed; ours must too."""

    class AlreadyClosed(_Ws):
        def recv(self, timeout=None):
            raise ConnectionClosed(None, None)

        def close(self):
            raise ConnectionClosed(None, None)

    ws = AlreadyClosed()
    body = _client(monkeypatch, ws)
    feed = body.state_feed(frequency=10.0)
    with pytest.raises(BodyLost):
        next(feed)
    assert body._lost is True

    body.disconnect()
    assert body._lost is True
