"""The kit starts a survey only when it is safe, and always lies down afterwards."""
import queue
import time

import agent_service
import survey


class FakeHome:
    def __init__(self):
        self.active, self.calls = False, []

    def sleep(self):
        self.active = False
        self.calls.append("sleep")


class FakeHandling:
    handled = False


def companion(monkeypatch, result=None, asleep_posts=None):
    posts, runs = asleep_posts if asleep_posts is not None else [], []
    monkeypatch.setattr(agent_service, "post", lambda path, body=None, timeout=30: posts.append(path))
    monkeypatch.setattr(agent_service, "run_home_survey", lambda stop=None: runs.append(True) or (result or {"stopped": None, "sent": 7, "verdict": "new", "name": "A new room"}))
    monkeypatch.setattr(agent_service.time, "sleep", lambda s: None)
    monkeypatch.setattr(agent_service, "SURVEY", 1)
    comp = object.__new__(agent_service.Companion)
    comp.home, comp.handling, comp.busy, comp.listener = FakeHome(), FakeHandling(), None, None
    comp.mic_borrowed, comp.app_running, comp.cooldown = False, False, 0.0
    comp.last_talk = time.monotonic() - 600
    comp.wake_q = queue.Queue()
    monkeypatch.setattr(comp, "start_listener", lambda borrow=True: None)    # no real microphone in a test
    comp.survey = survey.Trigger(settle_s=0.0, quiet_s=20.0)
    return comp, posts, runs


def carry(comp):
    comp.survey.note_held(0.0, True)
    comp.survey.note_held(1.0, False)


def test_an_asleep_robot_wakes_looks_and_lies_down(monkeypatch):
    comp, posts, runs = companion(monkeypatch)
    comp._survey("set_down", True)
    assert runs == [True]
    assert posts.index("/api/motors/set_mode/enabled") < posts.index("/api/move/play/wake_up") < posts.index("/api/move/play/goto_sleep")


def test_an_open_conversation_is_closed_first(monkeypatch):
    comp, posts, runs = companion(monkeypatch)
    comp.home.active = True
    comp._survey("set_down", False)
    assert comp.home.calls == ["sleep"] and runs == [True]
    assert "/api/move/play/wake_up" not in posts and posts[-1] == "/api/move/play/goto_sleep"


def test_a_lifted_robot_is_left_alone(monkeypatch):
    comp, posts, runs = companion(monkeypatch, result={"stopped": "lifted", "sent": 1})
    comp.handling.handled = True
    carry(comp)
    assert comp.survey_tick(100.0, False) is False
    assert posts == [] and runs == []


def test_no_carry_watch_means_no_survey(monkeypatch):
    comp, posts, runs = companion(monkeypatch)
    comp.handling = None
    carry(comp)
    assert comp.survey_tick(100.0, True) is False
    assert posts == [] and runs == []


def test_set_down_starts_one_survey(monkeypatch):
    comp, posts, runs = companion(monkeypatch)
    carry(comp)
    assert comp.survey_tick(100.0, True) is True
    comp.busy.join(5)
    assert runs == [True]
    assert comp.survey_tick(200.0, True) is False


def test_off_in_kit_env(monkeypatch):
    comp, posts, runs = companion(monkeypatch)
    monkeypatch.setattr(agent_service, "SURVEY", 0)
    carry(comp)
    assert comp.survey_tick(100.0, True) is False and runs == []


def test_no_idle_survey_without_home(monkeypatch):
    """The chat app modes have no Home to send pictures to: auto-sleep stays as it was."""
    comp, posts, runs = companion(monkeypatch)
    comp.home, comp.app_running = None, True
    ran = []
    monkeypatch.setattr(agent_service, "AUTO_SLEEP_MIN", 1)
    monkeypatch.setattr(agent_service, "WAKE_WORD", 0)
    comp._run = lambda fn, *args: ran.append(fn.__name__)
    comp.wake_q, comp.booted, comp.next_app_poll, comp.return_at = agent_service.queue.Queue(), False, 1e18, 0.0
    comp.tick(time.time(), False, True, True)
    assert "_sleep" in ran and "_survey" not in ran
