"""THERMAL-01 agent hooks use the shared governor and recover after cooling."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import thermal_shed
import agent_service
import home_body


class Sampler:
    def __init__(self, temp=65.0, throttled=False):
        self.temp = temp
        self.throttled = throttled

    def read(self):
        return self.temp, self.throttled


def install(monkeypatch, **kwargs):
    sampler = Sampler(**kwargs)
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


def test_h9_the_warm_up_line_is_said_once_per_warm_episode(monkeypatch):
    """H9: crossing 70 C says the line once, and cooling clears it so the next warm spell says it again."""
    sampler, shed = install(monkeypatch)
    said = []
    assert shed.warm_line(said.append) is False          # cool: nothing to say
    assert said == []

    sampler.temp = 70.0
    assert shed.vision_hz == 2.0
    assert shed.warm_line(said.append) is True
    assert said == [thermal_shed.WARM_CLIP]
    assert shed.warm_line(said.append) is False          # still warm: not again
    assert said == [thermal_shed.WARM_CLIP]

    sampler.temp = 60.0
    assert shed.vision_hz == 5.0
    sampler.temp = 71.0
    assert shed.warm_line(said.append) is True
    assert said == [thermal_shed.WARM_CLIP, thermal_shed.WARM_CLIP]


def test_h9_the_fault_eyes_show_at_85_c_and_under_firmware_throttling(monkeypatch):
    """H9: the red fault look is for a real fault: 85 C, or the firmware cutting clocks for heat."""
    sampler, shed = install(monkeypatch)
    assert agent_service.heat_fault() is None

    sampler.temp = 85.0
    assert shed.fault is True
    assert agent_service.heat_fault() == agent_service.ERROR

    sampler.temp = 65.0
    assert shed.fault is False
    assert agent_service.heat_fault() is None

    sampler.throttled = True
    assert shed.fault is True
    assert agent_service.heat_fault() == agent_service.ERROR


def test_h9_the_main_loop_says_the_line_only_when_awake_and_shows_the_fault(monkeypatch):
    """H9: wired into the agent: no talking asleep, one line awake, and the loop picks the fault look."""
    import inspect

    sampler, shed = install(monkeypatch)
    sampler.temp = 71.0
    said = []
    comp = type("Comp", (), {"say_clip": lambda self, clip: said.append(clip)})()
    monkeypatch.setattr(agent_service, "carry_line_must_wait", lambda comp: False)
    agent_service.heat_line(comp, asleep=True)
    assert said == []
    agent_service.heat_line(comp, asleep=False)
    agent_service.heat_line(comp, asleep=False)
    assert said == [thermal_shed.WARM_CLIP]
    loop = inspect.getsource(agent_service.main)
    assert "heat_line(comp, asleep)" in loop and "elif heat_fault():" in loop


def test_h9_the_state_frame_carries_the_thermal_state(monkeypatch):
    """H9: Home sees the level, the temperature, the vision rate and the fault flag."""
    import home_report

    sampler, shed = install(monkeypatch)
    monkeypatch.setattr(thermal_shed, "SHED", shed)
    sampler.temp = 76.0
    body = home_report.frame(False, False, False, None, None, None)
    assert body["thermal"] == {"level": "gestures_suspended", "temp_c": 76.0, "vision_hz": 2.0, "fault": False}

    sampler.throttled = True
    assert home_report.frame(False, False, False, None, None, None)["thermal"]["fault"] is True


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


def test_h9_the_warm_up_line_has_a_recording_in_the_robot_pack():
    """H9: the line is said from the robot's own clips, so the pack must hold it."""
    from pathlib import Path

    import clip_rules

    kit = Path(__file__).resolve().parents[1]
    pack = clip_rules.load_pack(str(kit / "clips"))
    assert clip_rules.pick_line(thermal_shed.WARM_CLIP, pack, str(kit / "no-home-clips"), None) in pack
