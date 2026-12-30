"""A warm computer does less: slower face reads, no gestures from 75 C."""
import threading
import time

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


def test_h5_hand_reads_are_paced_at_two_a_second_when_hot(monkeypatch):
    monkeypatch.setattr(thermal_shed, "SHED", Shed(vision_hz=2.0))
    now = [100.0]
    reads = []
    paced = home_body.ReadPacer(clock=lambda: now[0]).paced(lambda: reads.append(now[0]) or b"jpeg")
    for _ in range(8):                       # two seconds of ticks at four a second, the hand feed's own pace
        paced()
        now[0] += 0.25
    assert len(reads) == 4                   # two a second from 70 C, not four


def test_h5_cool_reads_keep_their_own_pace(monkeypatch):
    monkeypatch.setattr(thermal_shed, "SHED", Shed())
    now = [100.0]
    reads = []
    paced = home_body.ReadPacer(clock=lambda: now[0]).paced(lambda: reads.append(now[0]) or b"jpeg")
    for _ in range(8):
        paced()
        now[0] += 0.25
    assert len(reads) == 8                   # unchanged: every tick reads


def test_h5_smile_reads_are_paced_and_off_the_motion_loop(monkeypatch):
    monkeypatch.setattr(thermal_shed, "SHED", Shed(vision_hz=2.0))
    now = [100.0]
    reads = []
    slow = threading.Event()

    def get_frame():
        slow.wait(5)                         # a read that takes its time, like the camera on the robot
        return "frame"

    reader = home_body.SmileReader(get_frame, lambda frame: frame, lambda crop: reads.append(crop), clock=lambda: now[0])
    started = time.monotonic()
    for _ in range(10):                      # the motion loop asks every tick and never waits
        reader.request()
        now[0] += 0.1
    assert time.monotonic() - started < 0.5
    slow.set()
    deadline = time.monotonic() + 5          # keep asking, as the loop would, until the next read lands
    while len(reads) < 2 and time.monotonic() < deadline:
        reader.request()
        now[0] += 0.1
        time.sleep(0.01)
    assert len(reads) == 2                   # one read in flight at a time, then the next due half a second later


def test_h5_smile_gap_is_the_face_poll_while_cool(monkeypatch):
    monkeypatch.setattr(thermal_shed, "SHED", Shed())
    reader = home_body.SmileReader(lambda: None, lambda frame: frame, lambda crop: None)
    assert reader.gap_s() == home_body.FACE_POLL_S
    monkeypatch.setattr(thermal_shed, "SHED", Shed(vision_hz=2.0))
    assert reader.gap_s() == 0.5