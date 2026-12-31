"""Child processes of the agent: reaped, their log handles closed, never waited on forever, and one bad frame does not end look to wake."""
import sys
import threading
import types

import pytest

import agent_service
import stare_feed


class _Stop(BaseException):
    pass


def test_plan_c9_journal_child_is_reaped_when_it_ends(monkeypatch):
    seen = []

    class Child:
        stdout = types.SimpleNamespace(__iter__=None, close=lambda: seen.append("closed"))

        def __init__(self, *a, **k):
            self.stdout = _Lines(seen)

        def poll(self):
            return 0

        def wait(self, timeout=None):
            seen.append("waited")

    def stop(_seconds):
        raise _Stop

    monkeypatch.setattr(agent_service.subprocess, "Popen", Child)
    monkeypatch.setattr(agent_service.time, "sleep", stop)
    with pytest.raises(_Stop):
        agent_service.journal_reader(None)
    assert seen == ["waited", "closed"]


class _Lines(list):
    def __init__(self, seen):
        super().__init__()
        self.close = lambda: seen.append("closed")


def test_plan_c9_child_log_handles_are_closed_in_the_agent(monkeypatch, tmp_path):
    handles = []

    def popen(*args, **kwargs):
        handles.append(kwargs["stderr"])
        return types.SimpleNamespace(stdout=[], stdin=None, poll=lambda: None)

    monkeypatch.setattr(agent_service, "KIT", str(tmp_path))
    monkeypatch.setattr(agent_service.subprocess, "Popen", popen)
    voice = types.SimpleNamespace(proc=None, settings=None, _read=lambda proc: None)
    agent_service.HomeVoice.start(voice)
    listener = types.SimpleNamespace(listener=None, listener_retry_at=0.0, _read_listener=lambda proc: None,
                                     posture=types.SimpleNamespace(muted=False))
    agent_service.Companion.start_listener(listener, borrow=False)
    assert len(handles) == 2 and all(handle.closed for handle in handles)


def test_plan_c9_a_hung_stare_worker_times_out(monkeypatch):
    monkeypatch.setattr(stare_feed, "ASK_TIMEOUT_S", 0.3, raising=False)
    worker = stare_feed.Worker([sys.executable, "-c", "import time; time.sleep(30)"])
    done = []

    def ask():
        try:
            worker.ask(b"x" * 1_000_000)          # larger than a pipe holds: the write blocks too
        except OSError as exc:
            done.append(exc)

    thread = threading.Thread(target=ask, daemon=True)
    thread.start()
    thread.join(5)
    stuck = thread.is_alive()
    worker.close()
    assert not stuck and done


def test_plan_c9_look_to_wake_still_runs_after_one_feed_error(monkeypatch):
    monkeypatch.setattr(stare_feed, "RETRY_S", 0.01)
    monkeypatch.setattr(stare_feed, "EVERY_S", 0.01)
    stopping, enabled, grabs = threading.Event(), threading.Event(), []
    enabled.set()

    def grab():
        grabs.append(1)
        if len(grabs) == 1:
            raise RuntimeError("camera hiccup")
        stopping.set()
        return None

    worker = types.SimpleNamespace(close=lambda: None)
    feed = stare_feed.StareFeed(grab, lambda: worker, lambda: None, lambda: True)
    feed.run(enabled, lambda: "medium", stopping)
    assert len(grabs) == 2
