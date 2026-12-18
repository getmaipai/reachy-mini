"""Starts the stand-in daemon (agent/tests/fake_daemon.py) as its own process for a test written in another language.

Prints its base address on one line, then serves until killed. ACCEPT_DOA_ANGLE (radians, the daemon's own convention) and ACCEPT_SPEECH_DETECTED
set what /api/state/doa reports."""
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fake_daemon  # noqa: E402

routes = {
    "/api/state/doa": {"angle": float(os.environ.get("ACCEPT_DOA_ANGLE", "1.5708")), "speech_detected": os.environ.get("ACCEPT_SPEECH_DETECTED", "0") == "1"},
    "/api/state/full": {"control_mode": "enabled", "head_pose": {"pitch": 0.0, "yaw": 0.0, "z": 0.0}},
}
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
