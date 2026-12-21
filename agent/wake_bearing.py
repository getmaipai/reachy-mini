"""Where the voice that said the wake word came from.

Pollen's daemon reads the microphone array's direction only while somebody asks for it, and its first answer after a quiet spell
is empty (their own note: the first reading lands about 100 ms after the first request). A single read at the wake therefore
got nothing, or the direction of whatever sounded after the word (2026-12-19: "wake read doa=None", no turn). So the direction
is sampled all the time the robot listens for the wake word (it rides on the state read the handling watch already makes) and
the wake picks the bearing out of the seconds in which the word was said.
"""
import math
from collections import deque

KEEP_S = 6.0                # history kept
WORD_S = 2.5                # the wake word was said within this long before it was reported
AGREE_DEG = 20.0            # readings this close are the same voice
CHANGED_DEG = 5.0           # with no speech flag, a direction that moved this much inside the window is a fresh one
LIMIT_DEG = 170.0


def room_deg(angle_rad, head_yaw_rad):
    """The microphone's angle (0 left, pi/2 front, pi right) as a direction to face, in degrees, left positive."""
    return math.degrees(head_yaw_rad + (math.pi / 2 - angle_rad))


class BearingHistory:
    def __init__(self):
        self.samples = deque()      # (monotonic time, degrees to face, speech flag)

    def note(self, now, state):
        """One daemon state reading that may carry "doa" and "head_pose"."""
        doa, pose = (state or {}).get("doa"), (state or {}).get("head_pose")
        if not isinstance(doa, dict) or not isinstance(pose, dict):
            return
        try:
            deg = room_deg(float(doa["angle"]), float(pose.get("yaw", 0.0)))
        except (KeyError, TypeError, ValueError):
            return
        self.samples.append((now, deg, bool(doa.get("speech_detected"))))
        while self.samples and now - self.samples[0][0] > KEEP_S:
            self.samples.popleft()

    def spoke_within(self, now, seconds):
        """True when the microphone array heard speech in the last `seconds`."""
        return any(speech and now - t <= seconds for t, _, speech in list(self.samples))

    def at_wake(self, heard_at):
        """Degrees to face for a wake word reported at heard_at, or None when the history cannot say."""
        window = [s for s in self.samples if heard_at - WORD_S <= s[0] <= heard_at + 0.2]
        if len(window) < 2:
            return None
        spoken = [deg for _, deg, speech in window if speech]
        if len(spoken) >= 2:
            best = max(([d for d in spoken if abs(d - center) <= AGREE_DEG] for center in spoken), key=len)
            best.sort()
            deg = best[len(best) // 2]
        elif abs(window[-1][1] - window[0][1]) >= CHANGED_DEG:
            deg = window[-1][1]         # no speech flag (it is sparse), but the direction moved while the word was said
        else:
            return None                 # a held value from before the word: not a direction
        return max(-LIMIT_DEG, min(LIMIT_DEG, deg))
