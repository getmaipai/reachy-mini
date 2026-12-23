"""HUM-95: a wave greets back and an open palm holds the robot still. Off until Home turns on robot.hand_gestures.

While it is on and a face is in view, a thread takes a camera frame four times a second and asks Home for the hand
points (never more than one request out, nothing written or logged). The feed and the gesture rules are shared by every bot
(maipai_bot_host.presence.hand_feed and hand_gestures). A gesture never does anything but those two moves.
"""
import time

from maipai_bot_host.presence import hand_feed
from maipai_bot_host.presence.hand_feed import EVERY_S, NOT_INSTALLED_S, OFF_S  # noqa: F401  (read here by the agent and tests)


def post_hands(base, cookie, jpeg):
    """(status, body) from POST /api/devices/me/hands over the pinned Home certificate. Status 0 when Home cannot be reached."""
    import home_pair
    return hand_feed.post_hands(base, cookie, jpeg, context=home_pair.ssl_context())


class HandFeed(hand_feed.HandFeed):
    """The shared feed (maipai_bot_host.presence.hand_feed), with the argument order the body helper uses."""

    def __init__(self, grab, post, detector, on_gesture, eligible, clock=time.monotonic):
        super().__init__(grab, post, on_gesture, eligible, detector, clock=clock)
