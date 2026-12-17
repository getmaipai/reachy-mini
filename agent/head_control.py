"""The one owner of the head during a conversation: every move the body helper makes is asked here first.

A face in view keeps the head. Only the face lock that follows it, something the person said, a cue from Home, another program
that is already moving it, a voice from where the face is, or a clear speaker well off to one side may move it."""
import math
import sys
import time

from home_hold import HOLD_NEAR_DEG

# Asked for aloud, following the face, already happening, or Home saying who is being talked to.
ALWAYS = ("spoken", "spoken hold", "face lock", "outside", "cue")
SWITCH_MIN_DEG = 45.0       # a clear speaker takes the head off a face only from at least this far (unmeasured starting value)
STALE_FACE_S = 3.0          # the same face position for this long is the finder repeating itself, not a person


class LiveFace:
    """A face reading, or None when the daemon's finder has been giving the very same answer for STALE_FACE_S."""

    def __init__(self):
        self.value, self.since = None, 0.0

    def reading(self, face, now):
        if face != self.value:
            self.value, self.since = face, now
        return None if face is not None and now - self.since >= STALE_FACE_S else face


class HeadController:
    def __init__(self, hold, mover, aim):
        self.hold, self.mover = hold, mover
        self.aim = aim                  # what was last asked of the head, (yaw, pitch) in degrees

    def refusal(self, source, now, change_deg):
        """Why source may not move the head now, or None when it may."""
        if source in ALWAYS or not self.hold.holding(now):
            return None
        if source == "voice clear":
            return None if abs(change_deg) >= SWITCH_MIN_DEG else "holding a face"
        if source == "voice" and abs(change_deg) <= HOLD_NEAR_DEG:
            return None                 # that is the person in view talking
        return "holding a face"

    def move(self, robot, manager, yaw, pitch, duration, now=None, source="unnamed", **kwargs):
        """Move the head if source may; return the aim, which stays as it was when refused."""
        now = time.monotonic() if now is None else now
        reason = self.refusal(source, now, yaw - self.aim[0])
        if reason is not None:
            print(f"move: {source} refused ({reason})", file=sys.stderr, flush=True)
            return self.aim
        self.aim = self.mover(robot, manager, yaw, pitch, duration, source=source, **kwargs)
        return self.aim
