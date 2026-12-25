"""Home's wordless gestures (notify_gesture: a nod for a face it cannot name, a perk): the robot half. From the received command to the
cue the body runs, with the reasons it holds still. Home's names: greetOnArrival.ts sends "arrival", propose.ts sends "perk"."""
import types

import agent_service
import home_gestures
import notify_gesture
import shared_look_runner
from test_home_notify import companion


class Body:
    def __init__(self):
        self.sent = []

    def command(self, item):
        self.sent.append(item)
        return True


LOG = []


def ready(monkeypatch, quiet=False):
    LOG.clear()
    monkeypatch.setattr(agent_service, "log", LOG.append)
    c = companion()
    c.home.body = Body()
    c.handling, c.quiet_values = None, {"household.quiet_hours.enabled": True} if quiet else None
    monkeypatch.setitem(agent_service.AGENT_STATE, "asleep", False)
    monkeypatch.setattr(agent_service, "GUARD", types.SimpleNamespace(faulted=False))
    monkeypatch.setattr(shared_look_runner, "quiet_now", lambda values: quiet)
    return c


def test_an_arrival_gesture_from_home_reaches_the_body_as_a_nod(monkeypatch):
    c = ready(monkeypatch)
    answer = c.home_command("notify_gesture", {"gesture": "arrival"})
    assert c.home.body.sent == [{"command": "gesture", "name": "nod"}]
    assert answer == {"result": "ran"}
    assert "gesture: nod asked of the body (arrival)" in LOG


def test_a_perk_is_a_greet_tilt(monkeypatch):
    c = ready(monkeypatch)
    c.home_command("notify_gesture", {"gesture": "perk"})
    assert c.home.body.sent == [{"command": "gesture", "name": "perk"}]


def test_each_reason_holds_the_gesture_and_is_logged(monkeypatch):
    for reason, setup in (("asleep", lambda c: agent_service.AGENT_STATE.update(asleep=True)),
                          ("being handled", lambda c: setattr(c, "handling", types.SimpleNamespace(handled=True))),
                          ("stuck or fallen", lambda c: setattr(agent_service.GUARD, "faulted", True))):
        c = ready(monkeypatch)
        setup(c)
        assert c.home_command("notify_gesture", {"gesture": "arrival"}) == {"result": f"held:{reason}"}
        assert c.home.body.sent == []
        assert f"gesture: nod held, {reason}" in LOG
    c = ready(monkeypatch, quiet=True)
    assert c.home_command("notify_gesture", {"gesture": "arrival"}) == {"result": "held:quiet hours"}
    assert c.home.body.sent == []


def test_an_unknown_gesture_or_no_body_is_held_not_a_crash(monkeypatch):
    c = ready(monkeypatch)
    assert c.home_command("notify_gesture", {"gesture": "cartwheel"}) == {"result": "held:unknown gesture"}
    assert c.home_command("notify_gesture", "nonsense") == {"result": "held:unknown gesture"}
    c.home = None
    assert c.home_command("notify_gesture", {"gesture": "arrival"}) == {"result": "held:no body"}
    assert "gesture: cartwheel held, unknown gesture" in LOG


def test_the_body_reads_a_gesture_line_and_runs_the_nod(capsys, monkeypatch):
    import home_body
    assert home_body.cue_command({"command": "gesture", "name": "nod"}) == ("cue", "nod", None)
    assert home_body.cue_command({"command": "gesture", "name": "perk"}) == ("cue", "perk", None)
    assert home_body.cue_command({"command": "gesture", "name": "cartwheel"}) is None
    cues = home_gestures.CueRunner()
    assert cues.nod((5.0, 0.0), 50.0) is None
    first, second = cues.steps
    assert first[1][2] > 0.0 and first[1][1] == 5.0 and second[1][2] == 0.0 and cues.kind == "nod"    # down, then back
    assert cues.nod((5.0, 0.0), 50.2) == "busy"


def test_body_start_line_lists_the_cues_it_will_play():
    import home_body
    line = home_body.cues_ready_line()
    assert line.startswith("cues ready: ")
    for name in ("startle", "sound", "nod", "perk", "greet"):
        assert name in line


def test_no_body_running_is_held_not_reported_as_ran(monkeypatch):
    """At rest (before any wake, or after a session) the body helper is not up: its command() says False. Home was told "ran" (2026-12-25)."""
    import home_client
    c = ready(monkeypatch)
    c.home.body = home_client.BodyFeatures(enabled=True)          # the real one, with no process
    assert c.home.body.proc is None
    assert c.home_command("notify_gesture", {"gesture": "arrival"}) == {"result": "held:no body"}
    assert "gesture: nod held, no body" in LOG
    assert not any("asked of the body" in line for line in LOG)
