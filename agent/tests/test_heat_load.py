"""A warm computer does less: slower face reads, and no gestures from 75 C."""
import home_body
import thermal_shed


class Shed:
    def __init__(self, vision_hz=5.0, gestures_suspended=False):
        self.vision_hz, self.gestures_suspended = vision_hz, gestures_suspended


def test_face_reads_slow_to_ten_a_second_when_warm(monkeypatch):
    monkeypatch.setattr(thermal_shed, "SHED", Shed())
    assert home_body.face_poll_s() == home_body.FACE_POLL_S
    monkeypatch.setattr(thermal_shed, "SHED", Shed(vision_hz=2.0))
    assert home_body.face_poll_s() == 0.1


def test_gestures_are_held_from_75_c_but_other_cues_are_not(monkeypatch):
    name = sorted(home_body.GESTURE_CUES)[0]
    monkeypatch.setattr(thermal_shed, "SHED", Shed(gestures_suspended=True))
    assert home_body.warm_block(name, None) == "too warm"
    assert home_body.warm_block(name, "speaking") == "speaking"
    assert home_body.warm_block("startle", None) is None
    monkeypatch.setattr(thermal_shed, "SHED", Shed())
    assert home_body.warm_block(name, None) is None
