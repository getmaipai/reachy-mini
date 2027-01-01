"""A quiet wake (the soft word) must never cost the wake word: the listener keeps hearing "Hey Reachy" beside Home's voice client
for the short window Home takes to answer or drop, as it does during a look-around (the card is shared, dsnoop)."""
import time

import agent_service
from test_listen_head_up import companion


def quiet_open(monkeypatch):
    comp = companion(monkeypatch, [])
    stopped, ran = [], []
    monkeypatch.setattr(comp, "stop_listener", lambda: stopped.append(1))
    monkeypatch.setattr(comp, "start_listener", lambda borrow=True: None)
    monkeypatch.setattr(comp, "_run", lambda fn, *a: ran.append(getattr(fn, "__name__", "?")))
    comp.home.active, comp.app_running = True, True
    comp.last_talk = time.monotonic()
    comp.listener = type("L", (), {"poll": lambda self: None})()                               # a running listener
    return comp, stopped, ran


def test_a_soft_wake_leaves_the_listener_running_and_a_real_wake_still_stops_it(monkeypatch):
    comp, stopped, _ = quiet_open(monkeypatch)
    for attr, value in (("_end_rest", lambda: None), ("_camera_back", lambda: None), ("_local_command", lambda: None)):
        monkeypatch.setattr(comp, attr, value, raising=False)
    monkeypatch.setattr(agent_service, "post", lambda *a, **k: None)
    comp.home.active, comp.app_running = False, False
    comp.local, comp.home_gone, comp.heard_at = None, False, None
    comp.home.wake = lambda *a: setattr(comp.home, "active", True)
    comp._wake_home("soft word")
    assert stopped == [] and comp.soft_window()
    comp._wake_home("wake word")
    assert stopped == [1]


def test_while_the_window_is_open_the_tick_keeps_the_listener_and_after_it_stops_it(monkeypatch):
    comp, stopped, _ = quiet_open(monkeypatch)
    comp.soft_until = time.monotonic() + 5
    comp.tick(100.0, False, True, True)
    assert stopped == []
    comp.soft_until = time.monotonic() - 1
    comp.tick(101.0, False, True, True)
    assert stopped == []                                   # since 2027-01-01 a real conversation keeps the listener too
    comp.home.active, comp.app_running = False, False
    comp.reconnect_until = None
    assert comp.listener_may_stop() is True                # and it may go once no conversation is open


def test_the_wake_word_said_in_the_window_is_a_real_wake_and_is_counted(monkeypatch):
    comp, stopped, ran = quiet_open(monkeypatch)
    comp.soft_until = time.monotonic() + 5
    comp.wake_q.put("WAKE 0.91")
    comp.tick(100.0, False, True, True)
    assert "soft_engaged" in ran                           # the head lifts: she was called
    assert comp.stats().wakes == 1 and ("wake word", "conversation") not in comp.stats().dropped
    assert not comp.soft_window()


def test_the_wake_word_in_a_real_conversation_wakes_home_again_and_is_counted(monkeypatch):
    """Until 2027-01-01 it was ignored and counted as dropped: Home was left to find the name in the words, and missed it."""
    comp, _, ran = quiet_open(monkeypatch)
    comp.soft_until = 0.0
    comp.voice_state = "listening"
    woken = []
    comp.home.wake = lambda since=None, bearing=None: woken.append(comp.home.woke_by)
    comp.wake_q.put("WAKE 0.91")
    comp.tick(100.0, False, True, True)
    assert woken == ["wake_word"] and comp.stats().wakes == 1 and comp.stats().dropped == {}
    comp.voice_state = "speaking"                          # the robot's own voice is dropped, and counted
    comp.cooldown = 0.0
    comp.wake_q.put("WAKE 0.91")
    comp.tick(120.0, False, True, True)
    assert woken == ["wake_word"] and comp.stats().dropped == {("wake word", "conversation"): 1}


def test_engaged_and_dropped_close_the_window(monkeypatch):
    comp, _, _ = quiet_open(monkeypatch)
    monkeypatch.setattr(agent_service, "post", lambda *a, **k: None)
    comp.soft_until = time.monotonic() + 5
    comp.soft_engaged()
    assert not comp.soft_window()
    comp.soft_until = time.monotonic() + 5
    comp.soft_dropped()
    assert not comp.soft_window()
