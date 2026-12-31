"""Somebody walking up: the face the camera sees keeps getting wider, and the antennas notice."""
import threading
import time
import types

import numpy as np

import home_body
from test_home_cue_wiring import wait_for
from test_turn_to import FakeRobot, FakeStdin, stub_body_modules


class Faces:
    """A face detector whose one face gets wider with every look."""

    width = 80

    def detect(self, frame):
        type(self).width = min(300, type(self).width + 20)
        return [types.SimpleNamespace(bbox=(10, 10, type(self).width, type(self).width), nose=(320, 240))]


def start(monkeypatch, on):
    robot = FakeRobot(yaw_deg=0.0)
    robot.media = types.SimpleNamespace(get_frame=lambda: np.zeros((480, 640, 3), np.uint8), get_frame_jpeg=lambda: None, close=lambda: None)
    holder = {}
    stub_body_modules(monkeypatch, robot, holder)
    vision = types.ModuleType("reachy_mini.vision.face_detector")
    vision.FaceDetector = Faces
    monkeypatch.setitem(__import__("sys").modules, "reachy_mini.vision.face_detector", vision)
    monkeypatch.setattr(home_body, "acquire_media", lambda: True)
    monkeypatch.setattr(home_body, "signal", types.SimpleNamespace(SIGTERM=15, signal=lambda *_a: None))
    monkeypatch.setattr(__import__("sys"), "stdin", FakeStdin([]))
    monkeypatch.setattr(home_body, "APPROACH_READ_S", 0.05)
    monkeypatch.setattr(home_body, "_noise_at", float("-inf"))
    monkeypatch.setenv("AGENT_APPROACH", on)
    Faces.width = 80
    threading.Thread(target=home_body.main, daemon=True).start()
    assert wait_for(lambda: holder.get("manager") is not None, 30)


def test_plan_p78_is_off_until_its_setting_is_on(monkeypatch):
    start(monkeypatch, "")
    time.sleep(0.5)
    assert home_body._noise_at == float("-inf") and Faces.width == 80


def test_plan_p78_a_face_growing_wider_perks_the_antennas(monkeypatch):
    start(monkeypatch, "1")
    assert wait_for(lambda: home_body._noise_at > 0)
