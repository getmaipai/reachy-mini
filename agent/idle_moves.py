"""The bigger idle moves: now and then, while the robot is awake with nothing to do, it plays one of Pollen's own dances or emotions.

Pollen's app does this after 3 idle minutes (idle_policy.py, read on the robot 2026-12-20). The robot here lies down after 10, so it
happens sooner, and only calm moves are picked: every one was measured on the robot, none is angry, scared or sad, none is long, and
the fast ones are left out (the daemon's governor would only clip them). A library move is written around straight ahead; `aimed`
turns it to where the head is looking, so it never swings the robot off a person or back to the front.

Pure apart from the move classes handed in. home_body asks `due` each tick while nothing else wants the head."""
import math
import os
import random

import numpy as np

GAP_S = (45.0, 120.0)           # idle time between two moves; uneven on purpose
EASE_S = 0.8                    # from the resting pose into the move, and back out of it
DANCES = ("side_to_side_sway", "head_tilt_roll", "pendulum_swing", "jackson_square", "groovy_sway_and_roll", "side_peekaboo", "chin_lead")
EMOTIONS = ("attentive1", "attentive2", "thoughtful1", "thoughtful2", "curious1", "calming1", "serenity1", "amazed1", "inquiring3",
            "waiting", "understanding1", "welcoming1", "relief1")
REST_ANTENNAS = (-0.1745, 0.1745)


def enabled():
    return os.environ.get("AGENT_IDLE_MOVES", "1") != "0"


class IdleMoves:
    def __init__(self, rng=None, now=0.0):
        self.rng = rng or random.Random()
        self.next_at = now + self.rng.uniform(*GAP_S)
        self.last = None

    def due(self, now):
        """("dance" or "emotion", name) for a move to start now, or None. It also plans the next one, and never repeats the last."""
        if now < self.next_at:
            return None
        self.next_at = now + self.rng.uniform(*GAP_S)
        kind = self.rng.choice(("dance", "emotion"))
        name = self.rng.choice([n for n in (DANCES if kind == "dance" else EMOTIONS) if n != self.last])
        self.last = name
        return kind, name


def aimed(move_class, inner, rest, body_deg, body_limit_deg):
    """inner turned to face where rest (a head pose matrix) looks, with the body at body_deg."""
    turn = np.array(rest, dtype=float)[:3, :3]

    class Aimed(move_class):
        @property
        def duration(self):
            return float(inner.duration)

        def evaluate(self, t):
            head, antennas, body = inner.evaluate(max(0.0, min(t, inner.duration - 1e-3)))
            pose = np.eye(4)
            if head is not None:
                pose[:3, :3], pose[:3, 3] = turn @ head[:3, :3], turn @ head[:3, 3]
            else:
                pose[:3, :3] = turn
            yaw = max(-body_limit_deg, min(body_limit_deg, body_deg + math.degrees(float(body or 0.0))))
            antennas = np.array(REST_ANTENNAS if antennas is None else antennas, dtype=float)
            return pose, antennas, math.radians(yaw)

    return Aimed()
