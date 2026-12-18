"""Keep Pollen's chat app from ever starting in a MaiPai mode (Home, Mini, your own AI).

Pollen's daemon starts its chat app by itself on an antenna touch and on the first wake after a restart. Its
touch detector also fired on our own wake lift (2026-12-18), so the app started, the kit stopped it, and the
stop threw the robot back to zero at full speed. The cure is to take the start away: the daemon's startup app
is cleared in every mode but stock, and the kit reads the antennas itself (TouchDetector) to wake from a touch.
"""
import time


def lock_out(get, put, log):
    """Clear the daemon's startup app when one is set. get() and put(body) call /api/apps/startup-app. True when it cleared one."""
    try:
        current = (get() or {}).get("startup_app")
        if not current:
            return False
        put({"startup_app": None})
        log(f"cleared the daemon's startup app ({current}): in this mode the chat app never starts by itself")
        return True
    except Exception as ex:
        log(f"could not clear the daemon's startup app: {ex}. The kit stops the chat app when it starts.")
        return False


class TouchDetector:
    """An antenna pushed away from where it rests, read from the kit's own polling of the daemon.

    Only a sleeping robot counts, and nothing counts for QUIET_S after the kit moved the robot itself (a wake or
    sleep move swings the antennas). A press needs two readings in a row, so one noisy sample is not a touch;
    after a press it waits until the antenna is back near rest.
    """

    PRESS_RAD = 0.25
    RELEASE_RAD = 0.10
    DRIFT_RAD = 0.10        # slower changes than this move the resting reference instead of counting as a press
    QUIET_S = 20.0

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.ref = None
        self.armed = True
        self.pending = 0
        self.quiet_until = 0.0

    def quiet(self, seconds=None):
        """The kit just moved the robot: ignore the antennas for a while and forget the resting reference."""
        self.quiet_until = self.clock() + (self.QUIET_S if seconds is None else seconds)
        self.ref, self.pending = None, 0

    def update(self, present, asleep):
        """One reading of both antennas (radians); True once when a touch starts."""
        if not asleep or not present or self.clock() < self.quiet_until:
            self.ref, self.pending = None, 0
            return False
        present = tuple(present)
        if self.ref is None:
            self.ref, self.armed, self.pending = present, True, 0
            return False
        delta = max(abs(p - r) for p, r in zip(present, self.ref))
        if not self.armed:
            if delta <= self.RELEASE_RAD:
                self.armed = True
            return False
        if delta >= self.PRESS_RAD:
            self.pending += 1
            if self.pending >= 2:
                self.armed, self.pending = False, 0
                return True
            return False
        self.pending = 0
        if delta <= self.DRIFT_RAD:
            self.ref = tuple(r + 0.1 * (p - r) for p, r in zip(present, self.ref))
        return False
