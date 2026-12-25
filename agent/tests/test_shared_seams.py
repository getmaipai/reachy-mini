"""Reachy implements only the seams of the shared behaviors (commons bot-host, capabilities wake_first, speaker_lease, wake_bearing,
humane_motion, idle_gaze, ambient_light); the policy lives there. Each seam passes the shared contract check, and the kit's modules are
the shared ones, not copies."""
import math

import camera_light
import gaze
import head_control
import humane_move
import speaker
import wake_bearing
import wake_first
from maipai_bot_host import seam_contracts as sc
from maipai_bot_host.expression import humane_move as shared_humane
from maipai_bot_host.presence import head_owner, idle_gaze
from maipai_bot_host.presence import wake_bearing as shared_bearing
from maipai_bot_host.speech import speaker_lease


def test_the_kits_modules_are_the_shared_ones():
    assert humane_move.Turn is shared_humane.Turn and humane_move.Breath is shared_humane.Breath
    assert head_control.HeadController is head_owner.HeadController
    assert gaze.Gaze is idle_gaze.Gaze
    assert wake_bearing.BearingHistory is shared_bearing.BearingHistory
    assert issubclass(speaker.Speaker, speaker_lease.Speaker)


def test_wake_first_is_the_shared_gate():
    from maipai_bot_host.speech import wake_first as shared
    assert wake_first.speak is shared.speak
    state = {"asleep": True}
    assert wake_first.speak(lambda: True, asleep=lambda: state["asleep"], wake=lambda: state.update(asleep=False), log=lambda m: None) == "said"
    assert state["asleep"] is False


def test_speaker_lease_seam():
    sc.check_speaker_lease(lambda path: speaker.Speaker(path=path))


def test_wake_bearing_seam():
    sc.check_wake_bearing(wake_bearing.ReachyDoa(lambda: {"doa": {"angle": math.pi / 2, "speech_detected": True}, "head_pose": {"yaw": 0.1}}))
    sc.check_wake_bearing(wake_bearing.ReachyDoa(lambda: {}))


def test_humane_motion_seam():
    poses = []
    sc.check_humane_motion(humane_move.ReachyHumane(lambda head, body, ease: poses.append((head, body, ease))))
    assert poses


def test_idle_gaze_seam():
    looks = []
    sc.check_idle_gaze(gaze.ReachyGaze(lambda kind, yaw, hold: looks.append((kind, yaw, hold))))
    assert looks


def test_ambient_light_seam():
    sensor = camera_light.ReachySensor("/dev/none", run=lambda *a, **k: type("R", (), {"stdout": "exposure: 100\nanalogue_gain: 0\n"})())
    sc.check_ambient_light(sensor)
    assert camera_light.room_level(sensor) == (1.0, 6.6)
    broken = camera_light.ReachySensor("/dev/none", run=lambda *a, **k: (_ for _ in ()).throw(OSError("no sensor")))
    assert camera_light.room_level(broken) == (None, None)


def test_the_main_loop_uses_the_seams(monkeypatch):
    import agent_service
    import home_body

    agent_service.BEARINGS.samples.clear()
    state = {"doa": {"angle": math.pi / 2 + 0.5, "speech_detected": True}, "head_pose": {"yaw": 0.0}}
    agent_service.note_bearing(1.0, state)
    agent_service.note_bearing(1.1, {"doa": {"angle": 1.0}})            # no head pose: not a reading
    agent_service.note_bearing(1.2, {})
    assert len(agent_service.BEARINGS.samples) == 1

    starts = []

    class Cues:
        def active(self):
            return False

        def start(self, kind, yaw, aim, now, hold=0.0):
            starts.append((kind, yaw, hold))

    class Hold:
        @staticmethod
        def holding(now):
            return False

    class Due:
        def due(self, now, rest_yaw):
            return ("about", 12.0, 2.0)

    monkeypatch.setattr(home_body, "room_is_empty", lambda: False)
    assert home_body.idle_gaze_step(Due(), Cues(), Hold, (0.0, 0.0), 5.0, False) is True
    assert starts == [("about", 12.0, 2.0)]
