"""The motor fault rule: stop moving it, and if it keeps reporting, ask for help. No retry loop.

The daemon logs a hardware error once a second and the motor latches it until power-off, so there is
nothing to retry: take the torque off, wait to see it is real, then say so.
"""
import time

from maipai_bot_host.presence import motor_fault as _fault
from maipai_bot_host.presence.motor_fault import (  # noqa: F401  (the kit and its tests read these here)
    ASK_AFTER_S,
    HELP_EVERY_S,
    QUIET_S,
    RESTOP_S,
)

ANTENNAS = ("right_antenna", "left_antenna")


class MotorGuard(_fault.MotorFault):
    """The shared motor fault rule (commons presence/motor_fault.py) with this robot's antennas as the motors it may stop alone."""

    def __init__(self, stop, ask, clock=time.monotonic):
        super().__init__(stop, ask, clock, light_motors=ANTENNAS)


class StockAppGuard:
    """In Home mode Pollen's chat app must not run beside Home (two voices, two sets of antenna moves).

    Pollen's daemon starts it on the first wake after a restart and on an antenna touch. This stops it, keeps
    stopping it, and asks for help only once if it keeps coming back.
    """

    CHECK_S = 1.0           # an antenna touch starts the chat app by itself; this cancels it within about a second
    RETRY_S = 30            # while it keeps running, stop it again this often
    TRIES = 3               # this many stops without it staying off: ask for help

    def __init__(self, state, stop, ask, clock=time.monotonic):
        self.state, self.stop, self.ask, self.clock = state, stop, ask, clock
        self.last = None
        self.stops = 0
        self.stopped_at = None
        self.asked = False

    def due(self):
        """True when a check is owed; it books the slot, so two callers never both check."""
        now = self.clock()
        if self.last is None or now - self.last >= self.CHECK_S:
            self.last = now
            return True
        return False

    def tick(self):
        now = self.clock()
        self.last = now
        if self.state() not in ("running", "starting"):
            if self.stopped_at is not None and now - self.stopped_at > 120:
                self.stops, self.stopped_at = 0, None          # it stayed off
            return
        if self.stopped_at is not None and now - self.stopped_at < self.RETRY_S:
            return
        self.stopped_at = now
        self.stops += 1
        self.stop()
        if self.stops >= self.TRIES and not self.asked:
            self.asked = True
            self.ask()


class BackendGuard(_fault.RestartBackoff):
    """Pollen's motor loop stops for good on a motor read that fails for a second, and nothing starts it again: the daemon answers
    "error" and the robot sits frozen until someone restarts it (nine hours on 2026-12-19). The shared restart backoff (commons
    presence/motor_fault.py) asks the daemon to restart its backend, waiting longer after each try that did not hold."""
