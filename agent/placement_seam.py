"""Where this robot stands: the body's part of the shared placement guess (maipai_bot_host.presence.placement).

The robot has no height sensor. Its camera sees faces, and its head knows how far it is tilted, so each look at a face gives
one number: how many degrees that face is above the camera's level line. The shared estimator turns a handful of those into
"low" (the floor, a low step), "raised" (a table, a shelf) or unknown, with a confidence. This file reads the two numbers and
does nothing else. Home words the result; when it is unknown nothing is sent and nothing is said.
"""
from maipai_bot_host.presence.placement import Placement, PlacementEstimator, face_elevation_deg  # noqa: F401  (tests read them here)

# Half the picture height over the focal length. The shared look code takes this camera's picture as 68.75 degrees wide, 16:9.
TAN_HALF_VFOV = 0.385
# Only a face near the middle of the picture counts: there the head's own tilt is nearly the whole answer, so an error in the
# lens number above moves the result by a few degrees at most.
CENTER_Y = 0.35
# Looks further apart than this may be from another spot (the robot was carried while nothing watched): start again.
STALE_S = 120.0


class Standing:
    """Feeds the shared estimator. `blocked()` is the handling watch's "a hand is on the robot"."""

    def __init__(self, blocked):
        self.blocked = blocked
        self.estimator = PlacementEstimator()
        self.last_at = None

    def see(self, now, face, pitch_deg):
        """One poll of the face finder: `face` is (x, y) from -1 to 1 or None, `pitch_deg` the head's pitch (nose down is positive)."""
        if self.blocked():
            self.estimator.lifted()
            self.last_at = None
            return
        if face is None or abs(float(face[1])) > CENTER_Y:
            return
        if self.last_at is not None and now - self.last_at > STALE_S:
            self.estimator.lifted()
        self.last_at = now
        self.estimator.saw_face(now, face_elevation_deg(-float(pitch_deg), float(face[1]), TAN_HALF_VFOV))

    def placement(self):
        if self.blocked():
            self.estimator.lifted()
            self.last_at = None
        return self.estimator.placement()

    def query(self):
        """What rides with a scene picture to Home: "" when the robot cannot tell, so nothing is claimed."""
        return self.placement().as_query()
