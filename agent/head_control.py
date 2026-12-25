"""The one owner of the head: commons `maipai_bot_host.presence.head_owner` (capability humane_motion). Re-exported here because the
kit asks for it by this name; the robot's own part is the mover each owner is built with (home_body.move_head)."""
from maipai_bot_host.presence.head_owner import (  # noqa: F401  (the kit and its tests read these here)
    ALWAYS,
    STALE_FACE_S,
    SWITCH_MIN_DEG,
    HeadController,
    LiveFace,
    NeverHolding,
    inside_owner,
)
