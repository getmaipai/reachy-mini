"""Every wake goes through one helper, motion_gate.wake, which always uses enable_when_allowed."""
import pathlib
import re

import agent_service
import handling_watch
import motion_gate

AGENT = pathlib.Path(__file__).resolve().parents[1]


def test_plan_aud1_only_the_gate_module_names_the_motors_on_route():
    named = [p.name for p in AGENT.glob("*.py") if re.search(r"motors/set_mode/enabled", p.read_text())]
    assert named == ["motion_gate.py"]


def test_plan_aud1_a_refused_look_around_wake_is_sent_again_with_the_lift(monkeypatch):
    sent, later, refuse = [], [], [True]

    def post(path, body=None, timeout=30):
        if path == motion_gate.ENABLE and refuse:
            refuse.pop()
            raise motion_gate.MoveRefused("refused: too soon.")
        sent.append(path)

    monkeypatch.setattr(agent_service, "post", post)
    monkeypatch.setattr(agent_service, "_later", lambda seconds, call: later.append(call))
    assert agent_service.enable_wake_motors(lift=True) is False
    assert sent == []
    later.pop()()
    assert sent == [motion_gate.ENABLE, motion_gate.WAKE_UP]


def test_plan_aud1_a_retry_nobody_wants_sends_nothing():
    sent, later, wanted = [], [], [True]

    def post(path):
        raise motion_gate.MoveRefused("refused: too soon.")

    motion_gate.wake(post, lambda s, call: later.append(call), wanted=lambda: bool(wanted))
    wanted.clear()
    later.pop()()
    assert sent == [] and later == []


def test_plan_aud1_a_refused_set_down_raises_so_the_next_reading_tries_again():
    said = []

    def post(path):
        raise motion_gate.MoveRefused("refused: too soon.")

    actions = handling_watch.HandlingActions(post, lambda *a: None, said.append)
    try:
        actions._wake_motors()
    except motion_gate.MoveRefused as ex:
        assert "sent again" not in str(ex)
    else:
        raise AssertionError("the refusal was swallowed")
