"""What the body helper shows for a reply: a mood, a sentence's gesture, a dance, a move taught by hand (plans P1, P25, P70, P71, P83).

Everything is planned as head steps in the cue runner, so the one head owner, the speed limit and the joint limits apply
exactly as they do to Home's cues. Nothing here talks to a motor.
"""
import math

from maipai_bot_host.presence import reply_shows

import reply_clips

STEP_S = 0.25
MOVE_S = 0.4              # one step of a gesture
DANCE_STEP_S = 0.9        # one sway of the dance
DANCE_SWAY_DEG = 10.0
DANCE_TURN_DEG = 6.0


def gesture_steps(name, aim, now):
    """The head steps of one shared primitive name (out and back to the aim), or [] when this body has none for it."""
    offsets = {          # (yaw, pitch, roll) from the aim
        "nod": [(0.0, 8.0, 0.0)],
        "tilt": [(0.0, 0.0, 10.0)],
        "perk": [(0.0, -6.0, 0.0)],
        "settle": [(0.0, 7.0, 0.0)],
        "glance": [(12.0, 0.0, 0.0)],
        "shake": [(8.0, 0.0, 0.0), (-8.0, 0.0, 0.0)],
    }.get(name)
    if not offsets:
        return []
    return [(now + i * (MOVE_S + 0.1), ("head", aim[0] + y, aim[1] + p, r, MOVE_S))
            for i, (y, p, r) in enumerate(offsets + [(0.0, 0.0, 0.0)])]


def pose_steps(points, aim, now):
    """Steps for ``(t, (yaw, pitch, roll[, right, left]))`` points measured from the aim."""
    steps = []
    for t, values in points:
        yaw, pitch, roll = values[:3]
        pose = (aim[0] + yaw, aim[1] + pitch, roll, STEP_S)
        steps.append((now + t - STEP_S, ("pose", *pose, values[3:5]) if len(values) >= 5 else ("head", *pose)))
    return steps


def frame_points(frames):
    """Points from a taught move's ``[t, yaw, pitch, roll]`` rows (degrees from where the move began); bad rows are dropped."""
    points = []
    for row in frames if isinstance(frames, list) else []:
        if isinstance(row, list) and len(row) == 4 and all(isinstance(v, (int, float)) and math.isfinite(v) for v in row):
            points.append((float(row[0]) + STEP_S, (float(row[1]), float(row[2]), float(row[3]))))
    return points[:80]


def mood_steps(mood, aim, now, antennas=(0.0, 0.0)):
    """(steps, what played) for a mood: Pollen's clip cut to 3 s and eased back, else the shared primitive."""
    clip = reply_clips.load_clip(mood)
    if clip is not None:
        plain, duration, sample = clip
        points = reply_shows.cut_with_ease(sample, duration, (0.0, 0.0, 0.0, *antennas), limit=reply_clips.CUT_S, step=STEP_S)
        return pose_steps(points, aim, now), f"{plain} clip"
    name = reply_shows.MOOD_PRIMITIVE.get(mood)
    return gesture_steps(name, aim, now), name


class Show:
    """The helper's small state: whether it is dancing and which way the next sway goes."""

    def __init__(self):
        self.dancing = False
        self.side = 1.0
        self.next_sway = 0.0

    def _run(self, cues, steps, now):
        cues.steps, cues.kind, cues.why, cues.announced = steps, "show", None, True
        cues.busy_until = steps[-1][0] + steps[-1][1][4] + 0.2

    def start(self, cues, item, aim, now, antennas=(0.0, 0.0), blocked=None):
        """Plan one "show" command. Returns the words for the log, or why it was skipped."""
        kind = item.get("kind")
        if kind == "dance":
            self.dancing = bool(item.get("on"))
            self.next_sway = now
            if not self.dancing and cues.kind == "show":
                cues.cancel()
            return "dance on" if self.dancing else "dance off"
        if blocked is not None:
            return f"skipped ({blocked})"
        if cues.active():
            return "skipped (busy)"
        what, steps = None, []
        if kind == "mood":
            steps, what = mood_steps(item.get("mood"), aim, now, antennas)
        elif kind == "gesture":
            what = item.get("name")
            steps = gesture_steps(what, aim, now)
        elif kind == "frames":
            what, steps = "taught move", pose_steps(frame_points(item.get("frames")), aim, now)
        if not steps:
            return "skipped (nothing to show)"
        self._run(cues, steps, now)
        return f"{kind}: {what}"

    def tick(self, cues, aim, now, blocked=None):
        """Queue the next sway of a dance when the head is free."""
        if not self.dancing or blocked is not None or cues.active() or now < self.next_sway:
            return False
        self.side = -self.side
        self.next_sway = now + DANCE_STEP_S
        self._run(cues, [(now, ("head", aim[0] + self.side * DANCE_TURN_DEG, aim[1], self.side * DANCE_SWAY_DEG,
                                DANCE_STEP_S / 2))], now)
        return True
