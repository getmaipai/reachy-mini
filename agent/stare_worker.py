"""The look to wake worker: one JPEG in, one JSON line out. Runs inside ~/maipai-agent/stare/.venv/bin/python.

Usage: stare_worker.py /path/to/face_landmarker.task
Nothing is written to disk: frames come over stdin and answers go to stdout.
"""
import json
import math
import struct
import sys
import time
import traceback

import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

WIDTH = 640                 # every picture goes out at this width: the model is happy with it and the pipe stays small
BLINK_LIMIT = 0.5           # both eyes shut past this means no eye contact
LOOK_LIMIT = 0.6            # eyes wandering past this means no eye contact
EYE_LOOKS = ("eyeLookInLeft", "eyeLookOutLeft", "eyeLookUpLeft", "eyeLookDownLeft",
             "eyeLookInRight", "eyeLookOutRight", "eyeLookUpRight", "eyeLookDownRight")


def make_landmarker(model):
    options = vision.FaceLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=model),
        running_mode=vision.RunningMode.VIDEO,
        num_faces=1,
        output_face_blendshapes=True,
        output_facial_transformation_matrixes=True)
    return vision.FaceLandmarker.create_from_options(options)


def eye_contact(categories):
    """True when the face looks back at us: eyes open and not wandering."""
    score = {item.category_name: item.score for item in categories}
    if score.get("eyeBlinkLeft", 0.0) > BLINK_LIMIT and score.get("eyeBlinkRight", 0.0) > BLINK_LIMIT:
        return False
    return all(score.get(name, 0.0) <= LOOK_LIMIT for name in EYE_LOOKS)


def read_picture(stdin):
    """One length and one JPEG, or None at end of input."""
    head = stdin.read(4)
    if len(head) < 4:
        return None
    jpeg = stdin.read(struct.unpack(">I", head)[0])
    return jpeg or None


def answer(landmarker, frame, stamp):
    """One face dict from RGB pixels at WIDTH, or None when no face was found."""
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame)
    result = landmarker.detect_for_video(image, stamp)
    if not result.face_landmarks:
        return None
    points = result.face_landmarks[0]
    xs = [point.x for point in points]
    size = max(xs) - min(xs)
    matrix = result.facial_transformation_matrixes[0]
    yaw = math.degrees(math.atan2(matrix[0][2], matrix[2][2]))
    pitch = math.degrees(math.asin(max(-1.0, min(1.0, -matrix[1][2]))))
    eyes = eye_contact(result.face_blendshapes[0]) if result.face_blendshapes else True
    return {"yaw": yaw, "pitch": pitch, "size": size, "eyes": eyes}


def _to_bgr(jpeg):
    """Decode a JPEG and hand back RGB pixels at WIDTH."""
    frame = cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        return None
    height = int(round(frame.shape[0] * WIDTH / frame.shape[1]))
    frame = cv2.resize(frame, (WIDTH, max(1, height)))
    return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)


def main():
    model = sys.argv[1]
    landmarker = make_landmarker(model)
    last = 0
    while True:
        jpeg = read_picture(sys.stdin.buffer)
        if jpeg is None:
            break
        frame = _to_bgr(jpeg)
        if frame is None:
            print(json.dumps({"face": None}), flush=True)
            continue
        stamp = max(time.monotonic_ns() // 1_000_000, last + 1)      # strictly increasing, as VIDEO mode wants
        last = stamp
        try:
            face = answer(landmarker, frame, stamp)
        except Exception as exc:      # one bad frame never ends the worker
            where = traceback.extract_tb(exc.__traceback__)[-1]
            print(f"look to wake worker skipped a frame ({type(exc).__name__}: {exc}, line {where.lineno})",
                  file=sys.stderr, flush=True)
            face = None
        print(json.dumps({"face": face}), flush=True)


if __name__ == "__main__":
    main()
