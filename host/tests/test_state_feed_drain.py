"""The state feed returns the newest frame and leaves nothing queued.

A pump that reads slower than the daemon's 10 Hz lets frames pile up, the websocket keepalive
reply is never sent and the feed closes after about 90 s (docs/design/reachy-experience/dashboard-feed-stall.md).
"""

import json
import types

from maipai_body.bodies.reachy_mini import client as mod


def test_state_feed_returns_the_newest_frame_and_leaves_nothing_queued(monkeypatch):
    def state(yaw):
        return json.dumps({"head_pose": None, "antennas_position": None, "body_yaw": yaw, "doa": None})

    class QueuedWs:
        def __init__(self):
            self.messages = [state(y) for y in (0.1, 0.2, 0.3, 0.4)]

        def recv(self, timeout=None):
            if not self.messages:
                raise TimeoutError
            return self.messages.pop(0)

        def close(self):
            pass

    ws = QueuedWs()
    monkeypatch.setattr(mod, "ws_connect", lambda url, open_timeout: ws)
    sdk = types.SimpleNamespace(client=types.SimpleNamespace(host="192.0.2.1", port=8000))

    def lost(error):
        raise AssertionError(error)

    body = types.SimpleNamespace(_reachy=sdk, _require_connected=lambda: None, _mark_lost=lost)
    frame = next(mod.ReachyMiniStateFeed(body))
    assert frame.body_yaw == 0.4
    assert ws.messages == []
