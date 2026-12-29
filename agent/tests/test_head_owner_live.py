"""PERCEPT-56: every move of the head is asked of the one HeadController: Home's cues, a glance, a sound, the look-around survey and
the reconnect sway. The low-level movers are wrapped here and fail the test when they run outside an owner's call."""
import json
import math
import time

import pytest

import agent_service
from maipai_bot_host.presence import idle_gaze as gaze  # the policy is shared; its constants live there
import head_control
import home_body
import home_gestures
import home_hold
import home_survey
import motion_gate
from test_home_cue_wiring import start, wait_for
from test_sweep_moves import FakeRobot, make_pose


class Spy:
    def __init__(self):
        self.outside, self.sources = [], []


def watch(monkeypatch):
    spy = Spy()
    for module, name in ((home_body, "move_head"), (home_gestures, "head_only")):
        real = getattr(module, name)

        def wrapped(*args, __real=real, __name=name, **kwargs):
            if not head_control.inside_owner():
                spy.outside.append(__name)
            return __real(*args, **kwargs)

        monkeypatch.setattr(module, name, wrapped)
    real_run, real_move = head_control.HeadController.run, head_control.HeadController.move

    def run(self, source, step, *a, **k):
        spy.sources.append(source)
        return real_run(self, source, step, *a, **k)

    def move(self, robot, manager, yaw, pitch, duration, now=None, source="unnamed", **kw):
        spy.sources.append(source)
        return real_move(self, robot, manager, yaw, pitch, duration, now=now, source=source, **kw)

    monkeypatch.setattr(head_control.HeadController, "run", run)
    monkeypatch.setattr(head_control.HeadController, "move", move)
    return spy


def test_the_real_loop_asks_the_owner_for_cues_glances_sounds_and_turns(monkeypatch):
    spy = watch(monkeypatch)
    monkeypatch.setattr(gaze, "GAP_S", (0.3, 0.6))
    monkeypatch.setattr(gaze, "HOLD_S", (0.1, 0.2))
    monkeypatch.setattr(home_gestures, "CUE_GAP_S", 0.1)
    monkeypatch.setattr(home_gestures, "SOUND_GAP_S", 0.1)
    monkeypatch.setattr(home_gestures, "SOUND_HOLD_S", 0.2)
    monkeypatch.setattr(home_gestures, "ABOUT_MIN_S", 0.2)
    monkeypatch.setattr(home_gestures, "ABOUT_DEG_PER_S", 400.0)
    monkeypatch.setattr(home_body, "MOVE_SETTLE_S", 0.1)
    manager, stdin = start(monkeypatch)
    assert wait_for(lambda: "glance" in spy.sources, 15.0)
    monkeypatch.setattr(gaze, "GAP_S", (1000.0, 2000.0))           # enough looks about; now the others, one at a time
    for line in ({"command": "sound", "yaw_deg": -45.0}, {"command": "cue", "cue": "offer", "bearing_rad": math.pi / 4},
                 {"command": "turn_to", "yaw": 20.0}, {"command": "look_up"}):
        before = len(spy.sources)
        time.sleep(1.5)                                             # let whatever was under way finish
        stdin.lines.append(json.dumps(line))
        wait_for(lambda: len(spy.sources) > before, 6.0)
    wait_for(lambda: {"glance", "cue"} <= set(spy.sources), 5.0)
    assert {"glance", "cue"} <= set(spy.sources), sorted(set(spy.sources))
    time.sleep(0.5)
    assert spy.outside == []                                        # no head move was made without asking the owner


def test_a_glance_is_refused_while_a_face_is_held_but_a_cue_from_home_is_not():
    import home_hold
    hold = home_hold.FaceHold()
    hold.see((0.0, 0.0), 100.0)
    owner = head_control.HeadController(hold, lambda *a, **k: (0.0, 0.0), (0.0, 0.0))
    assert owner.refusal("glance", 100.5, 30.0) == "holding a face"
    assert owner.refusal("sound", 100.5, 30.0) == "holding a face"
    assert owner.refusal("survey", 100.5, 30.0) == "holding a face"
    assert owner.refusal("cue", 100.5, 30.0) is None
    assert owner.refusal("face lock", 100.5, 30.0) is None


def test_person_lock_refuses_a_far_clear_voice_and_idle_recenter_after_quiet():
    hold = home_hold.FaceHold()
    owner = head_control.HeadController(hold, lambda *a, **k: (0.0, 0.0), (0.0, 0.0))
    owner.lock(0.0)
    owner.saw_face()
    assert owner.refusal("voice clear", 25.0, 60.0) == "locked on a person"
    assert owner.refusal("recenter", 25.0, 0.0) == "locked on a person"


def test_a_refused_look_about_cue_does_not_clear_the_face_hold(monkeypatch):
    hold = home_hold.FaceHold()
    hold.see((0.0, 0.0), 100.0)
    owner = head_control.HeadController(hold, lambda *a, **k: (0.0, 0.0), (0.0, 0.0))
    owner.lock(0.0)
    cues = home_gestures.CueRunner()
    assert cues.start("about", 30.0, (0.0, 0.0), 100.0) is None
    assert home_body.run_due_cues(cues, owner, None, None, 100.0) is None
    assert hold.holding(100.0)


def test_the_look_around_survey_moves_only_through_an_owner(monkeypatch):
    seen = []
    real = motion_gate.goto_from_here

    def spy(*args, **kwargs):
        seen.append(head_control.inside_owner())
        return real(*args, **kwargs)

    monkeypatch.setattr(motion_gate, "goto_from_here", spy)
    robot = FakeRobot(yaw=0.0, body=0.0)
    monkeypatch.setattr(motion_gate.time, "sleep", lambda s: None)
    move = home_survey.survey_mover(robot, make_pose)
    assert move(30.0, 0.0) == (30.0, 0.0)
    assert seen == [True]
    assert robot.gotos                                              # it really went to the robot


def test_the_reconnect_sway_moves_only_through_an_owner(monkeypatch):
    posted = []
    monkeypatch.setattr(agent_service, "get_json", lambda path: {"head_pose": {"yaw": 0.1, "pitch": 0.0}})
    monkeypatch.setattr(agent_service, "post", lambda path, body: posted.append((path, head_control.inside_owner())))
    companion = agent_service.Companion.__new__(agent_service.Companion)
    companion.handling, companion.sway = None, None
    companion.head = head_control.HeadController(head_control.NeverHolding, None, (0.0, 0.0))
    companion._sway()
    assert posted == [("/api/move/goto", True)]
    assert companion.head.aim != (0.0, 0.0)
