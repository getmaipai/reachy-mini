"""Torque release for a head that stands far from its command (commons presence/stall_release). AGENT_STALL_RELEASE=1 turns it on.

This file is the robot's seam: one daemon state sample in, and the two motor calls out. It covers the head and the body turn;
the state the kit reads carries no antenna positions. Torque comes back only when the head reads close to its command again,
so it never jumps. Not yet tried on a robot."""
import math
import time

from maipai_bot_host.hal.seam import HeadPose
from maipai_bot_host.presence.motor_types import Commanded
from maipai_bot_host.presence.stall_release import PresentPose, StallRelease

MOTORS = ("body_rotation",) + tuple(f"stewart_{n}" for n in range(1, 7))
SETTLE_S = 1.0      # a command that changed this recently is a move still running (unmeasured)


def _pose(values):
    return None if not values else HeadPose(yaw=values.get("yaw", 0.0), pitch=values.get("pitch", 0.0), roll=values.get("roll", 0.0))


class StallWatch:
    def __init__(self, limp, hold, held, clock=time.monotonic):
        self._held, self.clock = held, clock
        self._state = {}
        self._target, self._settle_until = None, -math.inf
        self.release = StallRelease(commanded=self._commanded, present=self._present, limp=limp, hold=hold, names=MOTORS, clock=clock)

    def _commanded(self):
        pose = self._state.get("target_head_pose")
        if not pose:
            return None
        return Commanded(pose=_pose(pose), antennas=None, body_yaw=self._state.get("target_body_yaw"), settle_until=self._settle_until)

    def _present(self):
        pose = self._state.get("head_pose")
        return None if not pose else PresentPose(pose=_pose(pose), body_yaw=self._state.get("body_yaw"))

    def observe(self, state):
        self._state = state
        if state.get("control_mode") == "disabled":
            self.release.reset()        # every motor is off already: nothing is straining, and nothing here turns one on
            return
        target = (state.get("target_head_pose"), state.get("target_body_yaw"))
        if target != self._target:
            self._target, self._settle_until = target, self.clock() + SETTLE_S
        self.release.tick(held=self._held())
