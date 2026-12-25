"""The shape of this robot's moves: only the seam. Head leads, body follows, eased curves, the dip and the antenna trail, and the
breathing are commons `maipai_bot_host.expression.humane_move` (capability humane_motion); its defaults are this robot's measured
limits. `ReachyHumane.goto` is where a planned pose reaches the motors (home_body supplies `set_pose`)."""
from maipai_bot_host.expression import humane_move as _shared
from maipai_bot_host.expression.humane_move import *  # noqa: F401,F403
from maipai_bot_host.expression.humane_move import (  # noqa: F401  (tests read these private helpers here)
    _curves,
    _hump,
    _lead_share,
)


class ReachyHumane(_shared.Humane):
    def __init__(self, set_pose):
        self.set_pose = set_pose        # set_pose(head, body, ease): head (yaw, pitch, roll) degrees, body degrees

    def goto(self, head, body, ease):
        self.set_pose(head, body, ease)
