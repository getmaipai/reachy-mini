"""The look to wake worker: one JPEG in, one JSON line out (every face in the picture). Runs inside ~/maipai-agent/stare/.venv/bin/python.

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
MAX_FACES = 4               # people judged in one picture, each alone: a couch full of people is still one look each
BLINK_LIMIT = 0.5           # both eyes shut past this means no eye contact
LOOK_LIMIT = 0.6            # eyes wandering past this means no eye contact
# Looking down is not in the list. The robot sits below the face, and from below the model reads eyes on the robot as
# looking down: 0.99 on a real face 60 cm away (2026-12-21), which turned every look away. Sideways and upward still rule it out.
EYE_LOOKS = ("eyeLookInLeft", "eyeLookOutLeft", "eyeLookUpLeft",
             "eyeLookInRight", "eyeLookOutRight", "eyeLookUpRight")


def make_landmarker(model):
    options = vision.FaceLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=model),
        running_mode=vision.RunningMode.VIDEO,
        num_faces=MAX_FACES,
        output_face_blendshapes=True,
        output_facial_transformation_matrixes=True)
    return vision.FaceLandmarker.create_from_options(options)


def eye_contact(categories):
    """True when the face looks back at us: eyes open and not wandering."""
    score = {item.category_name: item.score for item in categories}
    if score.get("eyeBlinkLeft", 0.0) > BLINK_LIMIT and score.get("eyeBlinkRight", 0.0) > BLINK_LIMIT:
        return False
    return all(score.get(name, 0.0) <= LOOK_LIMIT for name in EYE_LOOKS)


def eye_reading(categories):
    """What the eyes were read as, for the log: the stronger blink and the strongest look direction."""
    score = {item.category_name: item.score for item in categories}
    if not score:
        return "eyes not read"
    blink = max(score.get("eyeBlinkLeft", 0.0), score.get("eyeBlinkRight", 0.0))
    name = max(EYE_LOOKS, key=lambda key: score.get(key, 0.0))
    return f"blink {blink:.2f}, {name} {score.get(name, 0.0):.2f}"


def eye_turn(categories):
    """How far the eyes are turned sideways in the head, -1 to 1. Positive is the way they go when the head is turned to
    negative yaw and the eyes come back to the camera (inner right, outer left), as measured on the robot 2026-12-21."""
    score = {item.category_name: item.score for item in categories}
    one = (score.get("eyeLookInRight", 0.0) + score.get("eyeLookOutLeft", 0.0)) / 2
    other = (score.get("eyeLookInLeft", 0.0) + score.get("eyeLookOutRight", 0.0)) / 2
    return one - other


def read_picture(stdin):
    """One length and one picture, or None at end of input."""
    head = stdin.read(4)
    if len(head) < 4:
        return None
    jpeg = stdin.read(struct.unpack(">I", head)[0])
    return jpeg or None


def answer(landmarker, frame, stamp):
    """One dict per face found in RGB pixels at WIDTH, the largest first. Each person is judged alone."""
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame)
    result = landmarker.detect_for_video(image, stamp)
    faces = []
    for index, points in enumerate(result.face_landmarks or []):
        xs = [point.x for point in points]
        matrix = result.facial_transformation_matrixes[index]
        yaw = math.degrees(math.atan2(matrix[0][2], matrix[2][2]))
        pitch = math.degrees(math.asin(max(-1.0, min(1.0, -matrix[1][2]))))
        shapes = result.face_blendshapes[index] if result.face_blendshapes else []
        faces.append({"x": (max(xs) + min(xs)) / 2, "yaw": yaw, "pitch": pitch, "size": max(xs) - min(xs),
                      "eyes": eye_contact(shapes) if shapes else True, "read": eye_reading(shapes),
                      "eye_turn": eye_turn(shapes)})
    return sorted(faces, key=lambda face: -face["size"])


said_size = False


RAW = b"RAW0"               # plain pixels from stare_feed.raw_picture: this mark, width, height, then BGR bytes


def _to_bgr(picture):
    """RGB pixels at WIDTH from what the feed sent: plain pixels (the fast way) or a JPEG."""
    global said_size
    if picture[:4] == RAW:
        width, height = struct.unpack(">HH", picture[4:8])
        if len(picture) != 8 + width * height * 3:
            return None
        frame = np.frombuffer(picture, dtype=np.uint8, offset=8).reshape(height, width, 3)
    else:
        frame = cv2.imdecode(np.frombuffer(picture, dtype=np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        return None
    height = int(round(frame.shape[0] * WIDTH / frame.shape[1]))
    if not said_size:
        said_size = True
        print(f"look to wake worker: pictures arrive {frame.shape[1]}x{frame.shape[0]} "
              f"({'plain pixels' if picture[:4] == RAW else 'JPEG'}), read at {WIDTH}x{height}", file=sys.stderr, flush=True)
    if frame.shape[1] != WIDTH:
        frame = cv2.resize(frame, (WIDTH, max(1, height)))
    return np.ascontiguousarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))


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
            print(json.dumps({"faces": []}), flush=True)
            continue
        stamp = max(time.monotonic_ns() // 1_000_000, last + 1)      # strictly increasing, as VIDEO mode wants
        last = stamp
        try:
            faces = answer(landmarker, frame, stamp)
        except Exception as exc:      # one bad frame never ends the worker
            where = traceback.extract_tb(exc.__traceback__)[-1]
            print(f"look to wake worker skipped a frame ({type(exc).__name__}: {exc}, line {where.lineno})",
                  file=sys.stderr, flush=True)
            faces = []
        print(json.dumps({"faces": faces}), flush=True)


if __name__ == "__main__":
    main()
