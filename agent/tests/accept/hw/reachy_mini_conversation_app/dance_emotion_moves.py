"""GotoQueueMove as the stock app has it: head yaw, pitch and body yaw go from start to target in a straight line over `duration` seconds."""
import math

import numpy as np


def _yaw_pitch(pose):
    return (math.degrees(math.atan2(pose[1][0], pose[0][0])), math.degrees(math.asin(max(-1.0, min(1.0, -pose[2][0])))))


class GotoQueueMove:
    def __init__(self, target_head_pose=None, start_head_pose=None, target_antennas=None, start_antennas=None,
                 target_body_yaw=None, start_body_yaw=None, duration=None):
        self.target_head_pose, self.start_head_pose = target_head_pose, start_head_pose
        # As the real one does: an array here raises "truth value is ambiguous" (robot, 2026-12-20).
        self.target_antennas, self.start_antennas = target_antennas or (0, 0), start_antennas or (0, 0)
        self.target_body_yaw, self.start_body_yaw = target_body_yaw, start_body_yaw
        self.duration = duration

    def evaluate(self, t):
        """(head pose, antennas, body yaw) a time t into the move."""
        from reachy_mini.utils import create_head_pose
        f = 0.0 if not self.duration or self.duration == float("inf") else max(0.0, min(1.0, t / self.duration))
        y0, p0 = _yaw_pitch(np.asarray(self.start_head_pose))
        y1, p1 = _yaw_pitch(np.asarray(self.target_head_pose))
        head = create_head_pose(0, 0, 0, 0, p0 + (p1 - p0) * f, y0 + (y1 - y0) * f, degrees=True)
        body = self.start_body_yaw + (self.target_body_yaw - self.start_body_yaw) * f
        return head, self.target_antennas, body


class DanceQueueMove:
    """Stands in for a library dance: two seconds, the head swinging 20 degrees each way around straight ahead."""

    duration = 2.0

    def __init__(self, name):
        self.name = name

    def evaluate(self, t):
        from reachy_mini.utils import create_head_pose
        yaw = 20.0 * math.sin(2 * math.pi * t / self.duration)
        return create_head_pose(0, 0, 0, 0, 0, yaw, degrees=True), np.array([0.4, -0.4]), 0.0


class EmotionQueueMove(DanceQueueMove):
    def __init__(self, name, library=None):
        super().__init__(name)


def emotions_library():
    return None
