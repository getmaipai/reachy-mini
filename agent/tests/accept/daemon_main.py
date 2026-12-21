"""Starts the stand-in daemon (agent/tests/fake_daemon.py) as its own process for a test written in another language.

Prints its base address on one line, then serves until killed. ACCEPT_DOA_ANGLE (radians, the daemon's own convention) and ACCEPT_SPEECH_DETECTED
set what /api/state/doa reports."""
import json
import math
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fake_daemon  # noqa: E402

routes = {
    "/api/state/doa": {"angle": float(os.environ.get("ACCEPT_DOA_ANGLE", "1.5708")), "speech_detected": os.environ.get("ACCEPT_SPEECH_DETECTED", "0") == "1"},
    "/api/daemon/status": {"state": "running", "media_released": False},
}
POSES = os.environ.get("ACCEPT_POSE_LOG")
FACE_FILE = os.environ.get("ACCEPT_FACE_FILE")      # {"world_yaw_deg": 25} while a face stands there; absent or {} when nobody does
FACE_GAIN_DEG, NOSE_Y = 17.0, 0.12                  # home_body.py's own numbers: the picture spans this many degrees of yaw per unit


def head_yaw_deg():
    """Where the robot library last put the head, read from the stand-in's own log."""
    try:
        with open(POSES, "rb") as log:
            log.seek(0, os.SEEK_END)
            log.seek(max(0, log.tell() - 600))
            lines = [line for line in log.read().decode().splitlines() if line.strip().startswith("{")]
        return float(json.loads(lines[-1])["head_yaw_deg"]) if lines else 0.0
    except (OSError, ValueError, KeyError):
        return 0.0


def face():
    """What the daemon's face tracker would report for a person standing at a fixed place in the room."""
    try:
        world = json.loads(open(FACE_FILE).read()).get("world_yaw_deg") if FACE_FILE and os.path.exists(FACE_FILE) else None
    except (OSError, ValueError):
        world = None
    if world is None:
        return {"face_target": {"detected": False}}
    sway = 0.03 * math.sin(time.time() * 2.3)         # a real finder's numbers never repeat exactly (the agent calls an unchanging answer nobody)
    x = max(-1.0, min(1.0, (head_yaw_deg() - float(world)) / FACE_GAIN_DEG + sway))     # a face to the left of the head sits left in the picture
    return {"face_target": {"detected": True, "x": x, "y": NOSE_Y}}


def state():
    """A live head is never perfectly still: a frozen pose would trip the agent's stillness watchdog, which restarts the conversation."""
    return {"control_mode": "enabled", "head_pose": {"pitch": 0.03 * math.sin(time.time() * 1.7), "yaw": 0.0, "z": 0.0}}


routes["/api/media/tracking/face"] = face
routes["/api/state/full"] = state
server, base = fake_daemon.start(routes)
print(base, flush=True)
doa_file = os.environ.get("ACCEPT_DOA_FILE")        # a test writes {"angle": radians} here while the robot runs to move the sound
while True:
    time.sleep(0.1)
    if doa_file and os.path.exists(doa_file):
        try:
            server.table["/api/state/doa"] = dict(server.table["/api/state/doa"], angle=float(json.loads(open(doa_file).read())["angle"]))
        except (ValueError, KeyError, OSError):
            pass
