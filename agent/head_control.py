"""The one owner of the head: commons `maipai_bot_host.presence.head_owner` (capability humane_motion). Re-exported here because the
kit asks for it by this name; the robot's own part is the mover each owner is built with (home_body.move_head)."""
import os

from maipai_bot_host.presence.head_owner import (  # noqa: F401  (the kit and its tests read these here)
    ALWAYS,
    STALE_FACE_S,
    SWITCH_MIN_DEG,
    HeadController,
    LiveFace,
    NeverHolding,
    inside_owner,
)
from maipai_bot_host.presence.motion_priority import MotionArbiter


AIM_MOVERS = ("spoken", "spoken hold")        # the moves that carry out what Home asked


def yield_to_aim(owner, aimed):
    """This robot's one extra rule on the shared owner: while aimed(now), nothing local moves the head. Returns owner."""
    shared = owner.refusal

    def refusal(source, now, change_deg):
        if source not in AIM_MOVERS and aimed(now):
            return "holding Home's aim"
        return shared(source, now, change_deg)

    owner.refusal = refusal         # move() and run() both ask through it
    return owner


def arbiter():
    """The one priority order with timed holds (commons presence/motion_priority), or None unless AGENT_MOTION_ORDER=1."""
    return MotionArbiter() if os.environ.get("AGENT_MOTION_ORDER", "").strip() == "1" else None
