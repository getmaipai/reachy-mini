"""Idle glances on this robot: only the seam. The policy (when a look is due, how far, where a face was) is commons
`maipai_bot_host.presence.idle_gaze` (capability idle_gaze). home_body asks `due` each tick while nothing else wants the head and
`ReachyGaze.look` runs the answer as a cue, so every move is asked of the one head owner."""
from maipai_bot_host.presence import idle_gaze as _shared
from maipai_bot_host.presence.idle_gaze import (  # noqa: F401  (the kit and its tests read these here)
    FACE_MEMORY_S,
    FACE_SHARE,
    GAP_S,
    HOLD_S,
    OFFSET_DEG,
    YAW_LIMIT_DEG,
    Gaze,
)


class ReachyGaze(_shared.GazeSeam):
    def __init__(self, run_cue):
        self.run_cue = run_cue      # run_cue(kind, yaw, hold_s): home_body's cue runner

    def look(self, kind, yaw, hold_s):
        self.run_cue(kind, yaw, hold_s)
