"""Honest hourly counters for the wake word (no audio, no words): how much of the time the robot could hear its name.

The service ticks this every few seconds with two facts: should the robot be listening (asleep or resting, no conversation) and
is the wake listener holding the microphone. Once an hour it returns one log line. Times use the monotonic clock.
"""

MAX_TICK_S = 60.0       # one tick counts at most this long, so a stalled loop cannot claim an hour it did not watch


class WakeStats:
    def __init__(self, now, hour_s=3600.0):
        self.hour_s = hour_s
        self.began = self.last = now
        self._reset()

    def _reset(self):
        self.waiting_s = 0.0      # seconds the robot should have been listening
        self.up_s = 0.0           # of those, seconds the listener held the microphone
        self.wakes = 0
        self.busy = 0
        self.near_scores = []
        self.ready_ms = []

    def tick(self, now, should_hear, listening):
        dt = min(max(now - self.last, 0.0), MAX_TICK_S)
        self.last = now
        if should_hear:
            self.waiting_s += dt
            if listening:
                self.up_s += dt

    def wake(self):
        self.wakes += 1

    def near(self, score):
        self.near_scores.append(score)

    def busy_open(self):
        self.busy += 1

    def ready(self, ms):
        self.ready_ms.append(int(ms))

    def report(self, now):
        """The line for the hour that just ended, or None while the hour is still running. Starts the next hour."""
        if now - self.began < self.hour_s:
            return None
        pct = 100.0 * self.up_s / self.waiting_s if self.waiting_s > 0 else 100.0
        best = f" (best {max(self.near_scores):.2f})" if self.near_scores else ""
        ready = ", ".join(f"{m} ms" for m in self.ready_ms) if self.ready_ms else "none"
        line = (f"wake stats, last hour: listener up {pct:.0f}% of {self.waiting_s:.0f} s it should listen; wakes {self.wakes}; "
                f"near misses {len(self.near_scores)}{best}; busy microphone opens {self.busy}; word to ready {ready}")
        self.began = now
        self._reset()
        return line
