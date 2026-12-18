"""Stand-in for Pollen's reachy_mini library, used only by acceptance tests.

Every goto_target and set_target appends one JSON line to the file named by ACCEPT_POSE_LOG.
"""
import json
import os
import time

import numpy as np

from reachy_mini.utils import pose_yaw_pitch


class ReachyMini:
    """The robot: a context manager that records every head and body move."""

    def __init__(self, connection_mode=None, media_backend=None, log_level=None):
        self._head_pose = np.eye(4)
        self._body_yaw = 0.0

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def __getattr__(self, name):
        # Any other attribute is a no-op callable.
        return lambda *args, **kwargs: None

    def goto_target(self, head=None, antennas=None, body_yaw=None, duration=None):
        self._apply(head, body_yaw)
        self._log("goto_target", head, body_yaw, duration)

    def set_target(self, head=None, antennas=None, body_yaw=None):
        self._apply(head, body_yaw)
        self._log("set_target", head, body_yaw, None)

    def get_current_head_pose(self):
        return self._head_pose

    def get_current_joint_positions(self):
        return ([self._body_yaw, 0, 0, 0, 0, 0, 0], [0.0, 0.0])

    def start_head_tracking(self):
        return None

    def stop_head_tracking(self):
        return None

    def get_tracked_face(self):
        return None

    def _apply(self, head, body_yaw):
        if head is not None:
            self._head_pose = np.asarray(head, dtype=float)
        if body_yaw is not None:
            self._body_yaw = float(body_yaw)

    def _log(self, call, head, body_yaw, duration):
        path = os.environ.get("ACCEPT_POSE_LOG")
        if not path:
            return
        yaw_deg = pitch_deg = None
        if head is not None:
            yaw, pitch = pose_yaw_pitch(head)
            yaw_deg = float(np.degrees(yaw))
            pitch_deg = float(np.degrees(pitch))
        row = {
            "t": time.time(),
            "call": call,
            "head_yaw_deg": yaw_deg,
            "head_pitch_deg": pitch_deg,
            "body_yaw_rad": float(body_yaw) if body_yaw is not None else None,
            "duration": float(duration) if duration is not None else None,
        }
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
