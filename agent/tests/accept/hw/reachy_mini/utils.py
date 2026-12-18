"""Pose helpers for the reachy_mini stand-in used by acceptance tests."""
import math

import numpy as np


def _rx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1.0, 0.0, 0.0, 0.0],
                     [0.0, c, -s, 0.0],
                     [0.0, s, c, 0.0],
                     [0.0, 0.0, 0.0, 1.0]])


def _ry(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0.0, s, 0.0],
                     [0.0, 1.0, 0.0, 0.0],
                     [-s, 0.0, c, 0.0],
                     [0.0, 0.0, 0.0, 1.0]])


def _rz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0.0, 0.0],
                     [s, c, 0.0, 0.0],
                     [0.0, 0.0, 1.0, 0.0],
                     [0.0, 0.0, 0.0, 1.0]])


def create_head_pose(x=0, y=0, z=0, roll=0, pitch=0, yaw=0, mm=False, degrees=False):
    """A 4x4 head pose: Rz(yaw) @ Ry(pitch) @ Rx(roll) with translation x, y, z."""
    if degrees:
        roll, pitch, yaw = math.radians(roll), math.radians(pitch), math.radians(yaw)
    scale = 0.001 if mm else 1.0
    pose = _rz(yaw) @ _ry(pitch) @ _rx(roll)
    pose[0, 3] = x * scale
    pose[1, 3] = y * scale
    pose[2, 3] = z * scale
    return pose


def pose_yaw_pitch(matrix):
    """The inverse of the Rz(yaw) @ Ry(pitch) @ Rx(roll) composition, in radians."""
    m = np.asarray(matrix, dtype=float)
    pitch = math.asin(-max(-1.0, min(1.0, m[2, 0])))
    yaw = math.atan2(m[1, 0], m[0, 0])
    return yaw, pitch
