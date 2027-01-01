"""When to blink, glance and look away, on this robot: only the seam. The rules are commons `maipai_bot_host.presence`
(idle_timing and mutual_gaze). Both behaviors are off unless agent.env turns them on."""
from maipai_bot_host.presence import idle_timing, mutual_gaze


class Blinks:
    """Blink gaps that hold still while the robot talks and blink when it stops (AGENT_IDLE_TIMING)."""

    def __init__(self, now):
        self.timing = idle_timing.IdleTiming(now=now)

    def due(self, now, speaking, kind="blink"):
        self.timing.note_speech(now, speaking)
        self.timing.tick(now)
        got = self.timing.due(now)
        return bool(got) and got[0] == kind


class Glances(Blinks):
    """Rare glances while quiet, more likely the longer the robot has been talking (AGENT_IDLE_TIMING)."""

    def due(self, now, speaking, kind="glance"):
        return super().due(now, speaking, kind)


class EyeContact:
    """Look at the person for a few seconds, glance aside, come back (AGENT_EYE_RHYTHM). True once as each glance starts."""

    def __init__(self):
        self.gaze = mutual_gaze.MutualGaze()
        self.away = False

    def glance_now(self, now, talking, face_held):
        faces = [mutual_gaze.FacingFace(0.0, 0.0, 0.0, 0.0, 1.0)] if talking and face_held else []
        away = self.gaze.update(now, faces, blocked=True).away    # blocked: no nod or tilt, only the looking
        started, self.away = away and not self.away, away
        return started
