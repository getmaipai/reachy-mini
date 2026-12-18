"""GotoQueueMove as the stock app has it: head yaw, pitch and body yaw go from start to target in a straight line over `duration` seconds."""
import math

import numpy as np


def _yaw_pitch(pose):
    return (math.degrees(math.atan2(pose[1][0], pose[0][0])), math.degrees(math.asin(max(-1.0, min(1.0, -pose[2][0])))))


class GotoQueueMove:
    def __init__(self, target_head_pose=None, start_head_pose=None, target_antennas=None, start_antennas=None,
                 target_body_yaw=None, start_body_yaw=None, duration=None):
        self.target_head_pose, self.start_head_pose = target_head_pose, start_head_pose
        self.target_antennas, self.start_antennas = target_antennas, start_antennas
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
