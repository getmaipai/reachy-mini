"""Small agent seam for the shared Reachy thermal governor."""

from maipai_bot_host.presence.thermal import ThermalMonitor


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

    def background_due(self, now, previous, *, urgent=False):
        """Keep urgent pictures immediate; pace routine frames at the shared rate."""
        if urgent or previous is None:
            return True
        return now - previous >= 1.0 / self.vision_hz


SHED = ThermalShed()
