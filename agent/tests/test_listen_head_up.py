"""The robot hears "Hey Reachy" the whole time its head is up: during a look-around and while Home reconnects."""
import pathlib
import subprocess
import time

import agent_service
import survey

ROOT = pathlib.Path(__file__).resolve().parents[1]


class FakeHome:
    def __init__(self):
        self.active, self.calls, self.said = False, [], []

    def sleep(self):
        self.active = False
        self.calls.append("sleep")

    def wake(self, since=None):
        self.active = True
        self.said.append(since)

    def confirmed(self, bearing=None):
        self.calls.append("confirmed")


class FakeHandling:
    handled = False


class FakeProc:
    """A stand-in for the look-around child: prints its SURVEY line, then waits to be stopped."""

    def __init__(self, result=None, chunks=("",), timeouts=0):
        self.result = result
        self.chunks = list(chunks)
        self.timeouts = timeouts
        self.stdout = self.stderr = None
        self.returncode = None
        self.killed = False

    def poll(self):
        return self.returncode

    def communicate(self, timeout=None):
        if self.timeouts > 0:
            self.timeouts -= 1
            raise subprocess.TimeoutExpired("home_survey.py", timeout)
        return "".join(self.chunks), ""

    def terminate(self):
        self.returncode = -15

    def kill(self):
        self.killed, self.returncode = True, -9


def companion(monkeypatch, events, result=None):
    posts = events
    monkeypatch.setattr(agent_service, "post", lambda path, body=None, timeout=30: posts.append(path))
    monkeypatch.setattr(agent_service.time, "sleep", lambda s: None)
    monkeypatch.setattr(agent_service, "SURVEY", 1)
    comp = object.__new__(agent_service.Companion)
    comp.home, comp.handling, comp.busy, comp.listener = FakeHome(), FakeHandling(), None, None
    comp.mic_borrowed, comp.app_running, comp.cooldown = False, False, 0.0
    comp.last_talk = time.monotonic() - 600
    comp.wake_q = agent_service.queue.Queue()
    comp.booted, comp.next_app_poll, comp.return_at = False, 1e18, 0.0
    comp.survey = survey.Trigger(settle_s=0.0, quiet_s=20.0)
    monkeypatch.setattr(comp, "_app_state", lambda: None)
    monkeypatch.setattr(agent_service, "set_volume_now", lambda: None)
    monkeypatch.setattr(agent_service, "set_volume_later", lambda *a: None)
    monkeypatch.setattr(comp, "return_mic", lambda: None)
    return comp


def carry(comp):
    comp.survey.note_held(0.0, True)
    comp.survey.note_held(1.0, False)


def listen_during_the_look_around(monkeypatch, events):
    """Run one look-around with a fake child and record what happened to the listener."""
    comp = companion(monkeypatch, events)
    ran = []

    def survey_run(stop=None):
        ran.append(stop)
        return {"stopped": None, "sent": 7, "verdict": "new", "name": "study"}

    monkeypatch.setattr(agent_service, "run_home_survey", survey_run)
    started = []
    monkeypatch.setattr(comp, "start_listener", lambda borrow=True: started.append(borrow))
    comp._survey("set_down", True)
    return comp, ran, started


def test_the_listener_runs_during_the_look_around(monkeypatch):
    events = []
    comp, ran, started = listen_during_the_look_around(monkeypatch, events)
    assert started and set(started) == {False}      # no microphone hand-back: dsnoop shares the card
    assert ran and callable(ran[0])
    assert comp.looking is False                    # over: the flag is off again


def test_a_dead_listener_is_started_again_while_looking(monkeypatch):
    comp = companion(monkeypatch, [])
    calls = []
    monkeypatch.setattr(comp, "start_listener", lambda borrow=True: calls.append(borrow))

    def survey_run(stop=None):
        for _ in range(3):
            stop()
        return {"stopped": None, "sent": 1}

    monkeypatch.setattr(agent_service, "run_home_survey", survey_run)
    comp._survey("set_down", False)
    assert len(calls) > 1 and set(calls) == {False}      # restarted, and never borrowing the microphone


def test_tick_keeps_the_listener_and_the_wake_queue_while_looking(monkeypatch):
    comp = companion(monkeypatch, [])
    comp.looking = True
    kept = []
    monkeypatch.setattr(comp, "start_listener", lambda borrow=True: kept.append(borrow))
    monkeypatch.setattr(comp, "stop_listener", lambda: kept.append("stopped"))
    comp.wake_q.put("WAKE 0.9")
    comp.tick(100.0, False, True, True)
    assert kept == [True] and not comp.wake_q.empty()   # still listening, nothing taken from the queue


def test_a_wake_word_during_the_look_around_stops_it_and_wakes_her(monkeypatch):
    comp = companion(monkeypatch, [])
    woke = []
    monkeypatch.setattr(comp, "_wake_home", lambda why: woke.append(why))
    monkeypatch.setattr(comp, "start_listener", lambda borrow=True: None)

    def survey_run(stop=None):
        comp.wake_q.put("WAKE 0.9")
        assert stop() is True                       # the queue stops the child at once
        return {"stopped": "called", "sent": 0}

    monkeypatch.setattr(agent_service, "run_home_survey", survey_run)
    comp._survey("set_down", True)
    assert woke == ["wake word"] and comp.heard_at is not None


def test_a_wake_queued_as_the_child_finishes_counts_too(monkeypatch):
    comp = companion(monkeypatch, [])
    woke = []
    monkeypatch.setattr(comp, "_wake_home", lambda why: woke.append(why))
    monkeypatch.setattr(comp, "start_listener", lambda borrow=True: None)
    monkeypatch.setattr(agent_service, "run_home_survey", lambda stop=None: comp.wake_q.put("WAKE 0.8")
                        or {"stopped": None, "sent": 3})
    comp._survey("set_down", False)
    assert woke == ["wake word"] and comp.heard_at is not None


def test_no_cooldown_gap_after_a_quiet_look_around(monkeypatch):
    comp = companion(monkeypatch, [])
    monkeypatch.setattr(agent_service, "run_home_survey", lambda stop=None: {"stopped": None, "sent": 5})
    monkeypatch.setattr(comp, "start_listener", lambda borrow=True: None)
    comp._survey("set_down", True)
    assert comp.cooldown <= time.time()             # no 20 s of silence
    kept = []
    monkeypatch.setattr(comp, "stop_listener", lambda: kept.append("stopped"))
    comp.tick(time.time(), False, True, True)
    assert kept == []                               # the next tick leaves it alone


def test_speech_during_the_look_around_wakes_nothing(monkeypatch):
    comp = companion(monkeypatch, [])
    woke, posted = [], []
    monkeypatch.setattr(comp, "_wake_home", lambda why: woke.append(why))
    monkeypatch.setattr(comp, "start_listener", lambda borrow=True: None)
    monkeypatch.setattr(agent_service, "post", lambda path, *a: posted.append(path))
    monkeypatch.setattr(agent_service, "run_home_survey", lambda stop=None: {"stopped": None, "sent": 2})
    comp._survey("set_down", True)
    assert woke == [] and "/api/move/play/goto_sleep" in posted


def test_the_log_line_and_the_trigger_take_a_wake_word_stop():
    line = survey.describe({"stopped": "called", "sent": 0})
    assert "called" in line and "0 pictures" in line
    t = survey.Trigger(settle_s=0.0, quiet_s=0.0)
    t.note_held(0.0, True)
    t.note_held(1.0, False)
    t.done(2.0, {"stopped": "called", "sent": 0})
    assert t.due(10.0, quiet_for=60.0) == "set_down"      # called away before one picture: the room is still not learned


def test_the_look_around_child_is_polled_so_full_pipes_never_block(tmp_path, monkeypatch):
    kit = tmp_path / "maipai-agent"
    kit.mkdir()
    monkeypatch.setattr(agent_service, "KIT", str(kit))
    proc = FakeProc(chunks=["SURVEY {\"stopped\": null, \"sent\": 4}\n"])
    seen = []
    monkeypatch.setattr(subprocess, "Popen", lambda cmd, **kw: (seen.append(cmd), proc)[1])
    result = agent_service.run_home_survey(stop=lambda: False)
    assert result == {"stopped": None, "sent": 4} and any(part.endswith("home_survey.py") for part in seen[0])


def test_a_wake_word_terminates_the_child_and_reports_it(tmp_path, monkeypatch):
    kit = tmp_path / "maipai-agent"
    kit.mkdir()
    monkeypatch.setattr(agent_service, "KIT", str(kit))
    proc = FakeProc(timeouts=1)
    monkeypatch.setattr(subprocess, "Popen", lambda cmd, **kw: proc)
    result = agent_service.run_home_survey(stop=lambda: True)
    assert result == {"stopped": "called", "sent": 0} and proc.returncode == -15


def test_the_listener_listens_while_reconnecting(monkeypatch):
    events = []
    comp = companion(monkeypatch, events)
    comp.reconnect_until = time.monotonic() + 60
    comp.retry_at = time.monotonic() + 30       # between two reconnect attempts
    comp.home.active = False
    comp.app_running = False                    # the retry opened the session, then it dropped again
    started = []
    monkeypatch.setattr(comp, "start_listener", lambda borrow=True: started.append(borrow))
    monkeypatch.setattr(comp, "stop_listener", lambda: started.append("stopped"))
    monkeypatch.setattr(comp, "_sway", lambda: None)
    monkeypatch.setattr(comp, "_run", lambda fn, *a: events.append(("run", a)))
    comp.listener = FakeProc()
    comp.tick(100.0, False, True, True)
    assert started == [True]
    comp.wake_q.put("WAKE 0.9")
    comp.tick(101.0, False, True, True)
    assert ("run", ("wake word",)) in events and comp.heard_at is not None


def test_an_open_home_session_keeps_its_wake_listener(monkeypatch):
    events = []
    comp = companion(monkeypatch, events)
    comp.reconnect_until = None
    comp.home.active = True
    comp.app_running = True
    comp.last_talk = time.monotonic()             # not an idle robot about to lie down
    stopped = []
    monkeypatch.setattr(comp, "start_listener", lambda borrow=True: stopped.append("started"))
    monkeypatch.setattr(comp, "stop_listener", lambda: stopped.append("stopped"))
    comp.listener = FakeProc()
    comp.tick(100.0, False, True, True)
    assert stopped == ["started"]                   # since 2027-01-01 the wake word is heard through a conversation too
    comp.home.active, comp.app_running = False, False   # it dropped again
    comp.reconnect_until = time.monotonic() + 60
    comp.retry_at = time.monotonic() + 30       # between two reconnect attempts
    comp.listener = None
    stopped.clear()
    comp.tick(101.0, False, True, True)
    assert stopped == ["started"]                   # and it listens again while the connection is retried

def test_a_dead_listener_does_not_delay_the_reconnect(monkeypatch):
    comp = companion(monkeypatch, [])
    comp.retry_at = 5.0
    dead = FakeProc()
    dead.returncode = 1
    comp.listener = dead
    comp.start_listener()
    assert comp.retry_at == 5.0 and comp.listener_retry_at > time.monotonic()
