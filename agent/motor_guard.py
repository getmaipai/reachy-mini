"""The motor fault rule: stop moving it, and if it keeps reporting, ask for help. No retry loop.

The daemon logs a hardware error once a second and the motor latches it until power-off, so there is
nothing to retry: take the torque off, wait to see it is real, then say so.
"""
import time

ANTENNAS = ("right_antenna", "left_antenna")
ASK_AFTER_S = 10.0        # still reporting this long after the stop: it is stuck
RESTOP_S = 10             # a wake re-enables every motor, so the stop is applied again this often
QUIET_S = 60.0            # no report for this long: it cleared
HELP_EVERY_S = 1800       # ask again this often while it stays stuck


class MotorGuard:
    def __init__(self, stop, ask, clock=time.monotonic):
        self.stop = stop            # stop(ids): torque off those motors, None for all of them
        self.ask = ask              # ask(motors): tell the person
        self.clock = clock
        self._clear()

    def _clear(self):
        self.motors = []
        self.since = self.last = self.stopped_at = 0.0
        self.asked_at = None

    @property
    def faulted(self):
        return bool(self.motors)

    def _stop(self):
        self.stopped_at = self.clock()
        antennas_only = all(motor in ANTENNAS for motor in self.motors)
        self.stop(list(self.motors) if antennas_only else None)

    def seen(self, motor):
        """One error report from the daemon."""
        now = self.clock()
        new = motor not in self.motors
        if not self.motors:
            self.since = now
        self.last = now
        if new:
            self.motors.append(motor)
        if new or now - self.stopped_at >= RESTOP_S:
            self._stop()

    def tick(self):
        """Call often: asks for help when it stays stuck, forgets it once the reports stop."""
        if not self.motors:
            return
        now = self.clock()
        if now - self.last > QUIET_S:
            self._clear()
            return
        stuck = self.last - self.since >= ASK_AFTER_S
        if stuck and (self.asked_at is None or now - self.asked_at >= HELP_EVERY_S):
            self.asked_at = now
            self.ask(list(self.motors))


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


class BackendGuard:
    """Pollen's motor loop stops for good on a motor read that fails for a second, and nothing starts it again: the daemon
    answers "error" and the robot sits frozen until someone restarts it (nine hours on 2026-12-19). This asks the daemon to
    restart its backend, waits longer after each try that did not hold, and says what the daemon reported.
    """

    FIRST_S = 5.0           # the first restart comes this soon after the loop is seen stopped
    MAX_S = 600.0           # the wait doubles after each try, up to this
    HELD_S = 120.0          # running this long: the restart held, start over with the short wait

    def __init__(self, status, restart, log, clock=time.monotonic):
        self.status, self.restart, self.log, self.clock = status, restart, log, clock
        self.wait = self.FIRST_S
        self.next_at = None
        self.tries = 0
        self.well_since = None

    def well(self):
        """The daemon answered a state read."""
        now = self.clock()
        if self.well_since is None:
            self.well_since = now
        if self.tries and now - self.well_since >= self.HELD_S:
            self.log(f"the motor loop has run for {self.HELD_S:g} s since the restart")
            self.tries, self.wait = 0, self.FIRST_S
        self.next_at = None

    def down(self):
        """A state read failed. True when a restart was asked for."""
        now = self.clock()
        self.well_since = None
        if self.next_at is None:
            self.next_at = now + self.FIRST_S
        if now < self.next_at:
            return False
        try:
            report = self.status() or {}
        except Exception:
            self.next_at = now + self.FIRST_S      # the daemon itself is away; systemd starts it again
            return False
        if report.get("state") != "error":
            self.next_at = now + self.FIRST_S      # starting or stopping: leave it alone
            return False
        self.tries += 1
        self.next_at = now + self.wait
        self.log(f"the daemon's motor loop stopped ({report.get('error') or 'no reason given'}); restarting it, try {self.tries}. "
                 f"If it stops again the next try is in {self.wait:g} s.")
        self.wait = min(self.MAX_S, self.wait * 2)
        try:
            self.restart()
        except Exception as ex:
            self.log(f"the daemon did not take the restart: {ex}. Turn the robot off and on if it stays frozen.")
        return True
