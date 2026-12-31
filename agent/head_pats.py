"""A pat on the head of a resting, awake robot (AGENT_HEAD_PAT=1). The rule is commons ``presence.head_pat``; this is Reachy's reading.

The daemon reports where the head is and where it was told to be. A hand moves the first away from the second.
"""
import time

from maipai_bot_host.hal.seam import HeadPose
from maipai_bot_host.presence.head_pat import HeadPatDetector

PATH = "/api/state/full?with_head_pose=true&with_target_head_pose=true"
POLL_S = 0.1


class HeadPats:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.detector = HeadPatDetector(clock=clock)

    def forget(self):
        """The robot slept: the last reading is old. The pat ladder keeps its count."""
        self.detector = HeadPatDetector(self.detector.ladder, clock=self.clock)

    def update(self, state, held):
        """One daemon reading: ``content``, ``warning`` or ``enough`` when a pat counts, else None."""
        present, told = state.get("head_pose"), state.get("target_head_pose")
        if not present or not told:
            return None
        pose = lambda p: HeadPose(pitch=p.get("pitch", 0.0), roll=p.get("roll", 0.0))
        return self.detector.update(pose(told), pose(present), now_s=self.clock(), held=held)
