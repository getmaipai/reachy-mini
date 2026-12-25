"""Honest hourly counters for the wake word (no audio, no words): how much of the time the robot could hear its name.

The service ticks this every few seconds with two facts: should the robot be listening (asleep or resting, no conversation) and
is the wake listener holding the microphone. Once an hour it returns one log line. Times use the monotonic clock.
"""

MAX_TICK_S = 60.0       # one tick counts at most this long, so a stalled loop cannot claim an hour it did not watch


class Bursts:
    """Counts bursts of speech-like sound from a per-block voiced flag (80 ms blocks); keeps no audio. Returns a burst's length in
    seconds on the block that ends it. Bursts under MIN_BURST_S are coughs and clicks and are not reported."""

    MIN_BURST_S = 0.5
    BLOCK_S = 0.08

    def __init__(self):
        self.blocks = 0
        self.short = None           # seconds of the run that just ended under MIN_BURST_S (a clap, a door); the caller reads and clears it

    def feed(self, voiced):
        if voiced:
            self.blocks += 1
            return None
        done, self.blocks = self.blocks * self.BLOCK_S, 0
        if 0.0 < done < self.MIN_BURST_S:
            self.short = done
        return done if done >= self.MIN_BURST_S else None


class WakeStats:
    def __init__(self, now, hour_s=3600.0):
        self.hour_s = hour_s
        self.began = self.last = now
        self._reset()

    def _reset(self):
        self.waiting_s = 0.0      # seconds the robot should have been listening
        self.up_s = 0.0           # of those, seconds the listener held the microphone
        self.wakes = 0            # wake-word wakes
        self.bursts = 0           # speech-like bursts of 0.5 s or more the room made while the robot listened
        self.burst_s = 0.0
        self.name_wakes = 0       # soft word (the name in a sentence) wakes
        self.dropped = {}         # (what, why) -> count: words heard and not acted on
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

    def burst(self, seconds):
        self.bursts += 1
        self.burst_s += seconds

    def name_wake(self):
        self.name_wakes += 1

    def ignored(self, what, why):
        self.dropped[(what, why)] = self.dropped.get((what, why), 0) + 1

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
        drops = ", ".join(f"{what} in {why} {n}" for (what, why), n in sorted(self.dropped.items())) or "none"
        ready = ", ".join(f"{m} ms" for m in self.ready_ms) if self.ready_ms else "none"
        line = (f"wake stats, last hour: listener up {pct:.0f}% of {self.waiting_s:.0f} s it should listen; wakes {self.wakes}; name wakes {self.name_wakes}; "
                f"ignored {drops}; speech bursts {self.bursts} ({self.burst_s:.0f} s); near misses {len(self.near_scores)}{best}; busy microphone opens {self.busy}; word to ready {ready}")
        self.began = now
        self._reset()
        return line


class Shadow:
    """The soft word in shadow mode: each name the head hears while the robot would have woken is written as one line, and the robot stays asleep.

    A line says the score and whether the real wake word followed within ``window_s`` seconds (so a name said as part of "Hey Reachy"
    and a name heard alone can be told apart). Only times and scores are kept: no audio, no words.
    """

    def __init__(self, window_s=5.0):
        self.window_s = window_s
        self.pending = []      # (heard_at, score) waiting for the window to close
        self.wakes = []        # monotonic times of the last real wakes

    def hit(self, now, score):
        self.pending.append((now, score))

    def real_wake(self, now):
        self.wakes = (self.wakes + [now])[-20:]

    def due(self, now):
        """The lines for every hit whose window has closed; each hit is reported once."""
        lines, keep = [], []
        for at, score in self.pending:
            if now - at < self.window_s:
                keep.append((at, score))
                continue
            followed = any(at <= w <= at + self.window_s for w in self.wakes)
            lines.append(f"soft word shadow: heard its name ({score:.2f}) and would have woken; the wake word followed within {self.window_s:.0f} s: {'yes' if followed else 'no'}")
        self.pending = keep
        return lines
