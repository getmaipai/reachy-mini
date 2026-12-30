"""Small agent seam for the shared Reachy thermal governor.

The ladder is commons (maipai_bot_host.presence.thermal): vision slows at 70 C, gestures suspend at 75 C and the idle level
drops to still at 78 C, each clearing 3 C below where it set. This file adds what this robot does with it: the warm-up line said
once per warm episode, the red fault eyes at 85 C or while the firmware is throttling, and the numbers Home is sent.
"""

from maipai_bot_host.presence.thermal import ThermalMonitor
from maipai_bot_host.speech.offline_clips import THERMAL as WARM_CLIP  # noqa: F401  (the tests read it here)


class ThermalShed:
    def __init__(self, sampler=None, *, monitor=None):
        self.monitor = monitor or ThermalMonitor(sampler)

    @property
    def state(self):
        return self.monitor.poll()

    @property
    def vision_hz(self):
        return self.state.vision_hz

    @property
    def gestures_suspended(self):
        return self.state.gestures_suspended

    @property
    def idle_still(self):
        return self.state.idle_still

    @property
    def fault(self):
        """A real fault: the module at 85 C, or the firmware cutting clocks for heat right now."""
        return self.state.fault

    def warm_line(self, say):
        """Says the warm-up line the first time the computer gets warm, and not again until it cools. True when it spoke."""
        self.state                                     # read now, so the line follows the reading that crossed 70 C
        if not self.monitor.take_line():
            return False
        say(WARM_CLIP)
        return True

    def background_due(self, now, previous, *, urgent=False):
        """Keep urgent pictures immediate; pace routine frames at the shared rate."""
        if urgent or previous is None:
            return True
        return now - previous >= 1.0 / self.vision_hz


SHED = ThermalShed()
