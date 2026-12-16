"""The face read must not wait for a fresh daemon status on every call.

The dashboard feed stalled after about 50 s because each face read waited for the
daemon's next 1 Hz status, so the pump read one frame a second from a 10 Hz feed
(docs/design/reachy-experience/dashboard-feed-stall.md). Only the first read may wait.
"""

import types

from maipai_body.bodies.reachy_mini import client as mod


def test_face_target_waits_only_for_the_first_status(monkeypatch):
    monkeypatch.setattr(mod.AudioConfigurator, "on_connect", lambda self: None)
    calls: list[bool] = []

    class Sdk:
        def get_tracked_face(self, wait, timeout):
            calls.append(wait)
            return types.SimpleNamespace(detected=False, x=0.0, y=0.0, roll=0.0)

    body = mod.ReachyMiniClient(reachy=Sdk())
    for _ in range(3):
        body.get_face_target()
    assert calls == [True, False, False]


def test_a_timeout_on_the_first_read_keeps_waiting_until_a_status_arrives(monkeypatch):
    monkeypatch.setattr(mod.AudioConfigurator, "on_connect", lambda self: None)
    calls: list[bool] = []

    class Sdk:
        def get_tracked_face(self, wait, timeout):
            calls.append(wait)
            if len(calls) == 1:
                raise TimeoutError("no status yet")
            return types.SimpleNamespace(detected=False, x=0.0, y=0.0, roll=0.0)

    body = mod.ReachyMiniClient(reachy=Sdk())
    body.get_face_target()
    body.get_face_target()
    body.get_face_target()
    assert calls == [True, True, False]
