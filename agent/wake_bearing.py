"""Where the wake word came from, on this robot: only the read. The history and the pick are commons
`maipai_bot_host.presence.wake_bearing` (capability wake_bearing).

Pollen's daemon reads the microphone array's direction only while somebody asks, and its first answer after a quiet spell is empty,
so the direction is sampled all the time the robot listens (it rides on the state read the handling watch already makes) and the
shared history picks the bearing out of the seconds in which the word was said. `ReachyDoa` is the seam: it takes the daemon's state."""
from maipai_bot_host.presence import wake_bearing as _shared
from maipai_bot_host.presence.wake_bearing import (  # noqa: F401  (the kit and its tests read these here)
    AGREE_DEG,
    CHANGED_DEG,
    KEEP_S,
    LIMIT_DEG,
    WORD_S,
    BearingHistory,
    room_deg,
    sample,
)


class ReachyDoa(_shared.DoaSeam):
    """read_doa() and head_yaw() from one daemon state reading, as `get_state()` returns it (a dict with "doa" and "head_pose")."""

    def __init__(self, get_state):
        self.get_state = get_state

    def _state(self):
        try:
            return self.get_state() or {}
        except Exception:
            return {}

    def read_doa(self):
        state = self._state()
        doa = state.get("doa")
        return doa if isinstance(doa, dict) and isinstance(state.get("head_pose"), dict) else None   # no head pose: not a usable reading

    def head_yaw(self):
        pose = self._state().get("head_pose")
        try:
            return float(pose.get("yaw", 0.0))
        except (AttributeError, TypeError, ValueError):
            return 0.0
