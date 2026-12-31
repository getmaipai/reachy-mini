"""Offline behavior checks for the Reachy supervisor's work scheduling."""
import os
import subprocess
import sys
import threading

import pytest

import agent_service
import safety_alarm
from test_home_notify import companion

AGENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_plan_f3_busy_worker_keeps_wake_until_release():
    comp = companion()
    entered, release, woke = threading.Event(), threading.Event(), threading.Event()
    comp.home.wake = lambda *a: woke.set()

    def hold():
        entered.set()
        release.wait(2)

    comp._run(hold)
    worker = comp.busy
    try:
        assert entered.wait(1)
        assert comp._run(comp._wake_and_chat, "wake word")
        assert not woke.is_set()
    finally:
        release.set()
        worker.join(2)
    assert woke.is_set()


def test_plan_f3_stock_check_does_not_occupy_wake_worker(monkeypatch):
    comp = companion()
    entered, release, woke = threading.Event(), threading.Event(), threading.Event()
    comp.home.wake = lambda *a: woke.set()
    monkeypatch.setattr(agent_service.STOCK_GUARD, "due", lambda: True)
    monkeypatch.setattr(agent_service.STOCK_GUARD, "tick", lambda: (entered.set(), release.wait(2)))
    try:
        comp.stock_tick()
        assert entered.wait(1)
        comp._run(comp._wake_and_chat, "wake word")
        assert woke.wait(1)
    finally:
        release.set()
        if getattr(comp, "stock_worker", None):
            comp.stock_worker.join(2)
        if comp.busy:
            comp.busy.join(2)


def test_plan_f3_the_same_event_from_two_sources_wakes_once():
    comp = companion()
    entered, release, wakes = threading.Event(), threading.Event(), []

    def wake():
        wakes.append(1)
        entered.set()
        release.wait(2)

    comp._run(wake)
    worker = comp.busy
    try:
        assert entered.wait(1)
        comp._run(wake)
    finally:
        release.set()
        worker.join(2)
    assert wakes == [1]


@pytest.mark.parametrize("kind", ["offer", "announce"])
def test_plan_f18_a_channel_wake_takes_its_turn_behind_the_worker(monkeypatch, kind):
    comp = companion()
    entered, release = threading.Event(), threading.Event()
    wakes = []
    monkeypatch.setitem(agent_service.AGENT_STATE, "asleep", True)
    monkeypatch.setattr(agent_service.announce, "run", lambda *a, **kw: True)
    monkeypatch.setattr(agent_service, "set_volume_now", lambda: True)      # no daemon here: do not wait for one

    def wake(**_kw):
        wakes.append(threading.current_thread())
        monkeypatch.setitem(agent_service.AGENT_STATE, "asleep", False)

    comp.home.wake = lambda *a: wake()

    def hold():
        entered.set()
        release.wait(5)

    comp._run(hold)
    worker = comp.busy
    channel = threading.Thread(target=comp.home_command, args=(kind, {"text": "Dinner is ready."}), daemon=True)
    try:
        assert entered.wait(1)
        channel.start()
        channel.join(0.3)
        assert not wakes, "Home's channel woke the robot while the worker was busy"
    finally:
        release.set()
        channel.join(5)
        worker.join(5)
    assert wakes == [worker]


def test_f8_a_long_announce_still_sends_heartbeats(monkeypatch):
    comp = companion()
    sent, beaten = [], threading.Event()

    class Channel:
        voice = None

        def send(self, frame):
            sent.append(frame)
            beaten.set()
            return True

    comp.channel = Channel()
    monkeypatch.setitem(agent_service.AGENT_STATE, "asleep", False)
    monkeypatch.setattr(agent_service, "CHANNEL_BEAT_S", 0.02, raising=False)
    monkeypatch.setattr(agent_service.announce, "run", lambda *a, **kw: beaten.wait(2))    # a line that takes until a beat is out

    assert comp.home_command("announce", {"text": "A long line."}) == {"result": "said"}
    assert sent and sent[0]["type"] == "heartbeat" and sent[0]["device_time"].endswith("Z")


def test_f8_the_alarm_never_waits_for_its_own_sound(monkeypatch, tmp_path):
    comp = companion()
    playing, release, played, stops = threading.Event(), threading.Event(), [], []

    def slow_play(path):
        played.append(path)
        playing.set()
        release.wait(5)

    monkeypatch.setattr(agent_service, "KIT", str(tmp_path))
    monkeypatch.setattr(agent_service, "SOUNDS", str(tmp_path / "sounds"))
    monkeypatch.setattr(agent_service, "play", slow_play)
    monkeypatch.setattr(agent_service.sound_out, "stop", lambda post: stops.append(1))
    monkeypatch.setattr(agent_service, "get_json", lambda *a, **kw: {"volume": 40})
    monkeypatch.setattr(agent_service, "post", lambda *a, **kw: {})
    comp.last_asleep = True

    def quickly(fn, *args):
        thread = threading.Thread(target=fn, args=args, daemon=True)
        thread.start()
        thread.join(3)                  # well under the 5 s the stand-in sound holds, with room for a busy machine
        return not thread.is_alive()

    try:
        assert quickly(comp.home_command, "alarm", {"alarm_id": "a1", "state": "active"}), "Home's command waited for the sound"
        assert playing.wait(1)
        comp.alarm._last_play -= 3600                 # Home's repeat never came: the backstop replays
        assert quickly(comp.alarm.tick), "the main loop's tick waited for the sound"
        assert quickly(comp.home_command, "alarm", {"alarm_id": "a1", "state": "cleared"}), "clearing waited for the sound"
        assert stops
    finally:
        release.set()
        safety_alarm.ACTIVE.clear()
    assert len(played) == 1, "a sound still waiting was played after Home cleared the alarm"


def test_f21_settings_do_not_load_the_voice_client_into_the_supervisor():
    code = """
import sys
sys.path[:0] = ['.', 'tests']
import conftest
import agent_service
from test_home_notify import companion
c = companion()
c.home = None
c.resting = None
c.home_command('settings_changed', {'values': {'robot.wake.stare': True, 'robot.hand_gestures': True,
                                              'robot.gaze_interest': True, 'robot.vision': 'none'}})
assert agent_service.body_features.BodyFeatures.hand_gestures
print('home_client' in sys.modules)
"""
    done = subprocess.run([sys.executable, "-c", code], cwd=AGENT, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    assert done.stdout.split()[-1] == "False"
