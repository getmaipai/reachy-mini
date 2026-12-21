"""The detector reads mediapipe's result by field name. A wrong name raised on every frame and look to wake never fired.

Found on the robot 2026-12-21 (mediapipe 0.10.18): the blendshapes field is `face_blendshapes`, not `facial_blendshapes`.
The result below carries exactly the field names of that version's FaceLandmarkerResult.
"""
import importlib
import sys
import types


def load_worker(monkeypatch):
    fake = types.ModuleType
    mp = fake("mediapipe")
    mp.Image, mp.ImageFormat = lambda **kwargs: kwargs, types.SimpleNamespace(SRGB=1)
    tasks, python, vision = fake("mediapipe.tasks"), fake("mediapipe.tasks.python"), fake("mediapipe.tasks.python.vision")
    for name, module in (("mediapipe", mp), ("mediapipe.tasks", tasks), ("mediapipe.tasks.python", python),
                         ("mediapipe.tasks.python.vision", vision), ("cv2", fake("cv2")), ("numpy", fake("numpy"))):
        monkeypatch.setitem(sys.modules, name, module)
    tasks.python, python.vision = python, vision
    monkeypatch.delitem(sys.modules, "stare_worker", raising=False)
    return importlib.import_module("stare_worker")


class Landmarker:
    def __init__(self, result):
        self.result = result

    def detect_for_video(self, image, stamp):
        return self.result


def result(**fields):
    point = lambda x: types.SimpleNamespace(x=x)
    base = dict(face_landmarks=[[point(0.3), point(0.6)]],
                face_blendshapes=[[types.SimpleNamespace(category_name="eyeBlinkLeft", score=0.0)]],
                facial_transformation_matrixes=[[[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]])
    base.update(fields)
    return types.SimpleNamespace(**base)


def test_a_face_comes_back_with_the_eyes_judged(monkeypatch):
    worker = load_worker(monkeypatch)
    face = worker.answer(Landmarker(result()), object(), 1)
    assert face["eyes"] is True and abs(face["size"] - 0.3) < 1e-9


def test_closed_eyes_are_not_eye_contact(monkeypatch):
    worker = load_worker(monkeypatch)
    shut = [[types.SimpleNamespace(category_name=name, score=0.9) for name in ("eyeBlinkLeft", "eyeBlinkRight")]]
    assert worker.answer(Landmarker(result(face_blendshapes=shut)), object(), 1)["eyes"] is False


def test_no_face_is_none(monkeypatch):
    worker = load_worker(monkeypatch)
    assert worker.answer(Landmarker(result(face_landmarks=[])), object(), 1) is None
