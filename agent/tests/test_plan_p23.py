"""The robot smiles back with a tilt that is never twice the same size, through the real body helper loop."""
import sys
import threading
import time
import types

import home_body
import smile_reflex
from test_home_cue_wiring import rolled, start, wait_for
from test_turn_to import FakeRobot


def test_plan_p23_two_smiles_give_two_tilt_sizes(monkeypatch):
    fire = threading.Event()

    class Reflex:
        def __init__(self, cue):
            self.cue = cue

        def observe(self, crop, **kwargs):
            if fire.is_set():
                fire.clear()
                self.cue()

    class Detector:
        def detect(self, frame):
            return []

    detector = types.ModuleType("reachy_mini.vision.face_detector")
    detector.FaceDetector = Detector
    monkeypatch.setitem(sys.modules, "reachy_mini.vision", types.ModuleType("reachy_mini.vision"))
    monkeypatch.setitem(sys.modules, "reachy_mini.vision.face_detector", detector)
    media = types.SimpleNamespace(get_frame=lambda: object(), get_frame_jpeg=lambda: None)
    plain = FakeRobot.__init__

    def with_camera(robot, yaw_deg):
        plain(robot, yaw_deg)
        robot.media = media

    monkeypatch.setattr(FakeRobot, "__init__", with_camera)
    monkeypatch.setattr(smile_reflex, "load", lambda cue: Reflex(cue))
    monkeypatch.setattr(home_body, "run_camera", lambda *a, **k: None)
    monkeypatch.setenv("AGENT_SMILE_REFLEX", "1")

    manager, _stdin = start(monkeypatch)
    sizes = []
    for n in (1, 2):
        fire.set()
        assert wait_for(lambda: len(rolled(manager)) >= 2 * n - 1, 10.0), [m.target_head_pose for m in manager.moves]
        sizes.append(abs(rolled(manager)[-1].target_head_pose[3]))
        time.sleep(2.0)                    # the tilt comes back before the next smile
    assert sizes[0] != sizes[1]
    assert all(0 < size <= 12.0 for size in sizes)      # never more than the wave's own tilt
