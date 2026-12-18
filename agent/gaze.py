"""Natural looking about while awake and idle: now and then a slow glance to one side or back to where someone was, then home again.

Pure: it holds no robot and no clock. home_body asks `due` each tick while nothing else wants the head, and runs what it answers
as a cue, so the head comes back to its resting attention by itself and every move is asked of the one head owner."""
import random

GAP_S = (8.0, 20.0)             # idle time between two looks; uneven on purpose (unmeasured starting values)
HOLD_S = (1.5, 3.5)             # how long the head stays on what it turned to
OFFSET_DEG = (18.0, 50.0)       # how far from the resting aim a look about goes
YAW_LIMIT_DEG = 55.0            # never turns further than this from straight ahead on its own
FACE_MEMORY_S = 600.0           # a place a person was is remembered this long
FACE_SHARE = 0.4                # of the looks, this share go back to where a face was, when one is remembered


class Gaze:
    def __init__(self, rng=None, now=0.0):
        self.rng = rng or random.Random()
        self.next_at = now + self.rng.uniform(*GAP_S)
        self.faces = []                 # (yaw, when seen), newest last

    def note_face(self, yaw, now):
        """A face was in view with the head facing yaw: a place a person is."""
        self.faces = [(y, t) for y, t in self.faces if now - t < FACE_MEMORY_S and abs(y - yaw) > 12.0][-3:] + [(yaw, now)]

    def due(self, now, rest_yaw):
        """(kind, yaw, hold seconds) for a look to start now, or None. kind is "face" or "about". It also plans the next one."""
        if now < self.next_at:
            return None
        self.next_at = now + self.rng.uniform(*GAP_S)
        places = [y for y, t in self.faces if now - t < FACE_MEMORY_S and abs(y - rest_yaw) >= 12.0]
        hold = self.rng.uniform(*HOLD_S)
        if places and self.rng.random() < FACE_SHARE:
            return "face", max(-YAW_LIMIT_DEG, min(YAW_LIMIT_DEG, self.rng.choice(places) + self.rng.uniform(-3.0, 3.0))), hold
        side = self.rng.choice((-1.0, 1.0))
        yaw = rest_yaw + side * self.rng.uniform(*OFFSET_DEG)
        if abs(yaw) > YAW_LIMIT_DEG:                    # too far that way: look the other way instead
            yaw = rest_yaw - side * self.rng.uniform(*OFFSET_DEG)
        return "about", max(-YAW_LIMIT_DEG, min(YAW_LIMIT_DEG, yaw)), hold
