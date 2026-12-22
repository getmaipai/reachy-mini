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
    face = worker.answer(Landmarker(result()), object(), 1)[0]
    assert face["eyes"] is True and abs(face["size"] - 0.3) < 1e-9


def test_closed_eyes_are_not_eye_contact(monkeypatch):
    worker = load_worker(monkeypatch)
    shut = [[types.SimpleNamespace(category_name=name, score=0.9) for name in ("eyeBlinkLeft", "eyeBlinkRight")]]
    assert worker.answer(Landmarker(result(face_blendshapes=shut)), object(), 1)[0]["eyes"] is False


def test_no_face_is_none(monkeypatch):
    worker = load_worker(monkeypatch)
    assert worker.answer(Landmarker(result(face_landmarks=[])), object(), 1) == []


def test_eyes_read_as_looking_down_still_count_because_the_robot_sits_below_the_face(monkeypatch):
    """Measured on the robot 2026-12-21: a face 60 cm away read eyeLookDownLeft 0.99 and was turned away every time."""
    worker = load_worker(monkeypatch)
    down = [[types.SimpleNamespace(category_name=name, score=0.99) for name in ("eyeLookDownLeft", "eyeLookDownRight")]]
    face = worker.answer(Landmarker(result(face_blendshapes=down)), object(), 1)[0]
    assert face["eyes"] is True and "eyeLook" in face["read"]
    aside = [[types.SimpleNamespace(category_name="eyeLookOutLeft", score=0.9)]]
    assert worker.answer(Landmarker(result(face_blendshapes=aside)), object(), 1)[0]["eyes"] is False


def test_every_face_in_the_picture_is_judged_alone(monkeypatch):
    """Several people in the room: the worker reports each face with where it is, the largest first."""
    worker = load_worker(monkeypatch)
    point = lambda x: types.SimpleNamespace(x=x)
    flat = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    shape = [types.SimpleNamespace(category_name="eyeBlinkLeft", score=0.0)]
    two = result(face_landmarks=[[point(0.10), point(0.20)], [point(0.50), point(0.80)]],
                 face_blendshapes=[shape, shape], facial_transformation_matrixes=[flat, flat])
    faces = worker.answer(Landmarker(two), object(), 1)
    assert [round(face["x"], 2) for face in faces] == [0.65, 0.15] and faces[0]["size"] > faces[1]["size"]
