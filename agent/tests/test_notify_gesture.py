"""Home's wordless gestures (notify_gesture: a nod for a face it cannot name, a perk): the robot half. From the received command to the
cue the body runs, with the reasons it holds still. Home's names: greetOnArrival.ts sends "arrival", propose.ts sends "perk"."""
import queue
import types

import agent_service
import home_gestures
import notify_gesture
import shared_look_runner
from test_home_notify import companion


class Pipe:
    """The voice client's stdin: what the agent writes to it. The body helper is in that other process."""
    def __init__(self):
        self.lines = []

    def write(self, text):
        self.lines.append(text)

    def flush(self):
        pass

    @property
    def sent(self):
        import json
        return [json.loads(line[len("body "):]) for line in self.lines if line.startswith("body ")]


LOG = []


def ready(monkeypatch, quiet=False):
    LOG.clear()
    monkeypatch.setattr(agent_service, "log", LOG.append)
    c = companion()
    c.home = agent_service.HomeVoice(queue.Queue())      # not test_home_notify's fake Home, which had a body the real one lacks
    assert type(c.home) is agent_service.HomeVoice and not hasattr(c.home, "body")     # the real class: the body is not in this process
    c.home.active, c.home.proc = True, types.SimpleNamespace(poll=lambda: None, stdin=Pipe())
    c.handling, c.quiet_values = None, {"household.quiet_hours.enabled": True} if quiet else None
    monkeypatch.setitem(agent_service.AGENT_STATE, "asleep", False)
    monkeypatch.setattr(agent_service, "GUARD", types.SimpleNamespace(faulted=False))
    monkeypatch.setattr(shared_look_runner, "quiet_now", lambda values: quiet)
    return c


def test_an_arrival_gesture_from_home_reaches_the_body_as_a_nod(monkeypatch):
    c = ready(monkeypatch)
    answer = c.home_command("notify_gesture", {"gesture": "arrival"})
    assert c.home.proc.stdin.sent == [{"command": "gesture", "name": "nod"}]
    assert answer == {"result": "ran"}
    assert "gesture: nod asked of the body (arrival)" in LOG


def test_a_perk_is_a_greet_tilt(monkeypatch):
    c = ready(monkeypatch)
    c.home_command("notify_gesture", {"gesture": "perk"})
    assert c.home.proc.stdin.sent == [{"command": "gesture", "name": "perk"}]


def test_each_reason_holds_the_gesture_and_is_logged(monkeypatch):
    for reason, setup in (("asleep", lambda c: agent_service.AGENT_STATE.update(asleep=True)),
                          ("being handled", lambda c: setattr(c, "handling", types.SimpleNamespace(handled=True))),
                          ("stuck or fallen", lambda c: setattr(agent_service.GUARD, "faulted", True))):
        c = ready(monkeypatch)
        setup(c)
        assert c.home_command("notify_gesture", {"gesture": "arrival"}) == {"result": f"held:{reason}"}
        assert c.home.proc.stdin.sent == []
        assert f"gesture: nod held, {reason}" in LOG
    c = ready(monkeypatch, quiet=True)
    assert c.home_command("notify_gesture", {"gesture": "arrival"}) == {"result": "held:quiet hours"}
    assert c.home.proc.stdin.sent == []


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
    c.home.proc = None                                            # no voice client running
    assert c.home_command("notify_gesture", {"gesture": "arrival"}) == {"result": "held:not resting"}      # awake, not resting: no motion
    assert "gesture: nod held, not resting" in LOG
    assert not any("asked of the body" in line for line in LOG)


# Gestures at rest: no body helper, head up, no conversation. The agent's own head control plays them.

def resting_robot(monkeypatch, quiet=False):
    import time
    import home_client
    c = ready(monkeypatch, quiet=quiet)
    c.home.proc = None                                          # no voice client: body_command() is False
    c.resting, c.busy, c.looking, c.rest_gesture_at = time.monotonic(), None, False, None
    c.sway, c.swayed_until = None, 0.0
    posts = []
    monkeypatch.setattr(agent_service, "get_json", lambda path, timeout=2: {"head_pose": {"yaw": 0.1, "pitch": 0.02, "roll": 0.0}})
    monkeypatch.setattr(agent_service, "post", lambda path, body=None, timeout=30: posts.append((path, body)))
    monkeypatch.setattr(agent_service.speaker.DEFAULT, "holder_prio", lambda: None)
    c.home.active = False
    return c, posts


def played(c):
    if getattr(c, "rest_gesture_thread", None) is not None:
        c.rest_gesture_thread.join(5)


def test_resting_robot_nods_and_home_is_told_ran(monkeypatch):
    c, posts = resting_robot(monkeypatch)
    assert c.home_command("notify_gesture", {"gesture": "arrival"}) == {"result": "ran"}
    played(c)
    assert "gesture: nod played at rest (arrival)" in LOG
    assert len(posts) == 2 and all(p[0] == "/api/move/goto" for p in posts)
    down, back = (p[1]["head_pose"] for p in posts)
    assert down["pitch"] > 0.02 and back["pitch"] == 0.02 and back["yaw"] == 0.1      # dips, then returns to where it was


def test_resting_robot_perk_tilts_and_returns(monkeypatch):
    c, posts = resting_robot(monkeypatch)
    assert c.home_command("notify_gesture", {"gesture": "perk"}) == {"result": "ran"}
    played(c)
    tilt, back = (p[1]["head_pose"] for p in posts)
    assert tilt["roll"] != 0.0 and back["roll"] == 0.0 and back["pitch"] == 0.02


def test_each_rest_reason_gives_an_honest_hold_and_no_motion(monkeypatch):
    cases = (("asleep", lambda c: agent_service.AGENT_STATE.update(asleep=True)),
             ("being handled", lambda c: setattr(c, "handling", types.SimpleNamespace(handled=True))),
             ("stuck or fallen", lambda c: setattr(agent_service.GUARD, "faulted", True)),
             ("not resting", lambda c: setattr(c, "resting", None)),
             ("speaking", lambda c: monkeypatch.setattr(agent_service.speaker.DEFAULT, "holder_prio", lambda: 1)),
             ("waking", lambda c: setattr(c, "looking", True)),
             ("too soon", lambda c: setattr(c, "rest_gesture_at", __import__("time").monotonic() - 3.0)))
    for reason, setup in cases:
        c, posts = resting_robot(monkeypatch)
        setup(c)
        assert c.home_command("notify_gesture", {"gesture": "arrival"}) == {"result": f"held:{reason}"}, reason
        played(c)
        assert posts == [], reason
        assert f"gesture: nod held, {reason}" in LOG
    c, posts = resting_robot(monkeypatch, quiet=True)
    assert c.home_command("notify_gesture", {"gesture": "arrival"}) == {"result": "held:quiet hours"}
    assert posts == []


def test_a_busy_wake_thread_is_waking(monkeypatch):
    import threading
    c, posts = resting_robot(monkeypatch)
    gate = threading.Event()
    c.busy = threading.Thread(target=gate.wait, daemon=True)
    c.busy.start()
    assert c.home_command("notify_gesture", {"gesture": "arrival"}) == {"result": "held:waking"}
    gate.set()
    assert posts == []


def test_a_second_gesture_inside_the_gap_is_held_too_soon(monkeypatch):
    c, posts = resting_robot(monkeypatch)
    assert c.home_command("notify_gesture", {"gesture": "arrival"}) == {"result": "ran"}
    played(c)
    assert c.home_command("notify_gesture", {"gesture": "perk"}) == {"result": "held:too soon"}
    assert len(posts) == 2


def test_no_home_client_at_all_still_says_no_body(monkeypatch):
    c, posts = resting_robot(monkeypatch)
    c.home = None
    assert c.home_command("notify_gesture", {"gesture": "arrival"}) == {"result": "held:no body"}
    assert posts == []


def test_the_real_voice_class_writes_a_body_line_only_while_a_conversation_is_open(monkeypatch):
    """The live bug (2026-12-25): the agent's HomeVoice has no body; the body is in the client process, reached by a "body {json}" line."""
    c = ready(monkeypatch)
    pipe = c.home.proc.stdin
    assert c.home.body_command({"command": "gesture", "name": "nod"}) is True
    assert pipe.lines == ['body {"command": "gesture", "name": "nod"}\n']
    c.home.active = False
    assert c.home.body_command({"command": "gesture", "name": "nod"}) is False
