"""Small agent seam for the shared Reachy thermal governor.

The ladder is commons (maipai_bot_host.presence.thermal): vision slows at 70 C, gestures suspend at 75 C and the idle level
drops to still at 78 C, each clearing 3 C below where it set. This file adds what this robot does with it: the warm-up line said
once per warm episode, the red fault eyes at 85 C or while the firmware is throttling, and the numbers Home is sent.
"""

import json
import time

from maipai_bot_host.presence.thermal import ThermalMonitor


MOTOR_TEMP_FILE = "/tmp/maipai-motor-temps.json"     # written by governed_daemon.MotorTempWatch inside Pollen's daemon
MOTOR_TEMP_STALE_S = 60.0


def _motor_temps():
    """The daemon's motor temperature file, or nothing when there is none or it is old."""
    try:
        with open(MOTOR_TEMP_FILE) as f:
            data = json.load(f)
        return data if time.time() - float(data["at"]) <= MOTOR_TEMP_STALE_S else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def read_motor_temperatures():
    """Each motor's name, degrees C and hot mark, for the shared system reading."""
    return _motor_temps().get("motors")


def __getattr__(name):
    """WARM_CLIP, read on first use: the clip list lives with the speech player, which needs scipy, and look to wake imports this
    file in an interpreter that has none."""
    if name == "WARM_CLIP":
        from maipai_bot_host.speech.offline_clips import THERMAL
        return THERMAL
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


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
    def motor_hot(self):
        return _motor_temps().get("hot") is True

    @property
    def gestures_suspended(self):
        return self.state.gestures_suspended or self.motor_hot

    @property
    def idle_still(self):
        return self.state.idle_still or self.motor_hot

    @property
    def fault(self):
        """A real fault: the module at 85 C, or the firmware cutting clocks for heat right now."""
        return self.state.fault

    def warm_line(self, say):
        """Says the warm-up line the first time the computer gets warm, and not again until it cools. True when it spoke."""
        self.state                                     # read now, so the line follows the reading that crossed 70 C
        if not self.monitor.take_line():
            return False
        say(__getattr__("WARM_CLIP"))
        return True

    def background_due(self, now, previous, *, urgent=False):
        """Keep urgent pictures immediate; pace routine frames at the shared rate."""
        if urgent or previous is None:
            return True
        return now - previous >= 1.0 / self.vision_hz


SHED = ThermalShed()
