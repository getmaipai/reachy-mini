"""A face the robot has found keeps the head: while that hold lasts, a voice from somewhere else does not pull it away."""


HOLD_LOST_S = 4.0       # a face not seen for this long is no longer held (unmeasured starting value)
HOLD_NEAR_DEG = 20.0    # a voice this close to where the head points is the held person talking


class FaceHold:
    """The last face the robot saw, and how long it still counts as being looked at."""

    def __init__(self):
        self.seen_at = None             # monotonic time of the last real face, None when nothing is held

    def see(self, face, now):
        """Refresh the hold; only a real face counts, an empty look says nothing."""
        if face is not None:
            self.seen_at = now

    def holding(self, now):
        """True while a face was seen within HOLD_LOST_S."""
        return bool(self.seen_at is not None and now - self.seen_at <= HOLD_LOST_S)

    def refuses(self, change_deg, now, clear=False):
        """True when a turn of this size would take the head off the held face.

        clear: Home's client heard five or more agreeing readings from that direction, so another person is clearly the
        one speaking and the head may switch to them."""
        return bool(not clear and self.holding(now) and abs(change_deg) > HOLD_NEAR_DEG)

    def clear(self):
        """Forget the face, because the head was moved elsewhere on purpose."""
        self.seen_at = None