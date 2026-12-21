"""What the robot says by itself when MaiPai Home is away: a low battery.

With Home answering, Home says it (in the companion's own words), so nothing here speaks then. The voltage must hold before
anything is said, each level is said once, and plugging in clears it. A fall is handling_watch.py's help lines and a lost
connection is the brain.lost lines.
"""
import home_report

LOW_HOLD_S, URGENT_HOLD_S = 120.0, 30.0
GAP_S = 60.0                # readings this far apart are not one hold
LOW, URGENT = "battery.low", "battery.urgent"


class Battery:
    def __init__(self):
        self._clear()

    def _clear(self):
        self.low_since = self.urgent_since = self.seen_at = None
        self.told = set()

    def update(self, now, data, offline, free):
        """data: the voltage reading ({volts, state}) or None. free: nobody is talking and nothing else has the floor.
        Returns the line to say now, or None."""
        try:
            state, volts = data["state"], round(float(data["volts"]), 2)
        except (KeyError, TypeError, ValueError):
            self.low_since = self.urgent_since = None
            return None
        if state == "plugged":
            self._clear()
            return None
        if self.seen_at is not None and now - self.seen_at > GAP_S:
            self.low_since = self.urgent_since = None
        self.seen_at = now
        low = volts <= home_report.WARN_VOLTS
        urgent = volts <= home_report.URGENT_VOLTS
        self.low_since = (now if self.low_since is None else self.low_since) if low else None
        self.urgent_since = (now if self.urgent_since is None else self.urgent_since) if urgent else None
        if not (offline and free):
            return None
        if urgent and URGENT not in self.told and now - self.urgent_since >= URGENT_HOLD_S:
            self.told |= {URGENT, LOW}
            return URGENT
        if low and LOW not in self.told and now - self.low_since >= LOW_HOLD_S:
            self.told.add(LOW)
            return LOW
        return None
