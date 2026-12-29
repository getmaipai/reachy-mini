"""THERMAL-01 agent hooks use the shared governor and recover after cooling."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import thermal_shed
import agent_service
import home_body


class Sampler:
    def __init__(self):
        self.temp = 65.0

    def read(self):
        return self.temp, False


def install(monkeypatch):
    sampler = Sampler()
    from maipai_bot_host.presence.thermal import ThermalMonitor
    shed = thermal_shed.ThermalShed(sampler, monitor=ThermalMonitor(sampler, interval_s=0.0))
    monkeypatch.setattr(thermal_shed, "SHED", shed)
    return sampler, shed


def test_real_agent_hooks_shed_each_rung_and_recover(monkeypatch):
    sampler, shed = install(monkeypatch)
    assert shed.vision_hz == 5.0
    assert shed.background_due(10.0, 9.7) is True

    sampler.temp = 72.0
    assert shed.vision_hz == 2.0
    assert shed.background_due(10.2, 10.0) is False
    assert shed.background_due(10.5, 10.0) is True

    sampler.temp = 76.0
    assert shed.gestures_suspended is True
    companion = object.__new__(agent_service.Companion)
    companion.rest_gesture_at = None
    companion.home = None
    companion.busy = None
    companion.looking = False
    companion.resting = 100.0
    companion.rest_sway_at = 0.0
    companion.rest_gesture_play("nod")
    assert companion.rest_gesture_at is None

    sampler.temp = 79.0
    class Gaze:
        def due(self, now, rest_yaw): return (now, rest_yaw, 1.0)
        def done(self, now): pass
    gaze = Gaze()
    class Cues:
        def active(self): return False
        def start(self, *args, **kwargs): return None
    class Hold:
        def holding(self, now): return False
    monkeypatch.setattr(home_body, "room_is_empty", lambda: False)
    assert home_body.idle_gaze_step(gaze, Cues(), Hold(), [0.0, 0.0], 10.0, False, idle_still=shed.idle_still) is False
    monkeypatch.setattr(agent_service, "get_json", lambda _path: {"head_pose": {"yaw": 0.0, "pitch": 0.0}})
    monkeypatch.setattr(agent_service, "post", lambda *_a, **_k: {})
    companion._sway()
    assert companion.sway is None

    sampler.temp = 60.0
    assert shed.vision_hz == 5.0
    assert shed.gestures_suspended is False
    assert shed.idle_still is False
    assert home_body.idle_gaze_step(gaze, Cues(), Hold(), [0.0, 0.0], 11.0, False, idle_still=shed.idle_still) is True


def test_unreadable_sample_keeps_current_agent_policy(monkeypatch):
    sampler, shed = install(monkeypatch)
    sampler.temp = 79.0
    assert shed.idle_still

    class Broken:
        def read(self):
            raise OSError("sensor unavailable")

    shed.monitor._sampler = Broken()
    assert shed.idle_still is True
    assert shed.gestures_suspended is True


def test_warm_awake_idle_has_no_breath_or_idle_shift(monkeypatch):
    """H1."""
    import numpy as np

    sampler, shed = install(monkeypatch)
    sampler.temp = 79.0

    class Move:
        def __init__(self, **kwargs):
            pass

    home_body.note_presence()
    idle = home_body.idle_at(Move, lambda *a, **k: a, 0.0, 0.0)()
    first = idle.evaluate(0.0)
    later = idle.evaluate(1.0)
    assert np.allclose(first[0], later[0])
    assert np.allclose(first[1], later[1])
