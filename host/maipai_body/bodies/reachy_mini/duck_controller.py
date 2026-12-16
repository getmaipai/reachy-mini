from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Action:
    kind: Literal["none", "duck", "flush", "resume"]
    gain: float
    outcome: str | None = None


class DuckController:
    """Deterministic duck, confirmation, and resume state machine."""

    DUCK_GAIN = 0.25
    CONFIRM_WINDOW = 0.6
    SHORT_VOICE = 0.16
    RESUME_DURATION = 0.2
    BUDGET_WINDOW = 10.0
    BUDGET_COUNT = 2
    COOLDOWN = 30.0

    def __init__(self) -> None:
        self._pending_since: float | None = None
        self._voice_started: float | None = None
        self._resume_started: float | None = None
        self._duck_times: list[float] = []
        self._cooldown_until = float("-inf")

    @staticmethod
    def _none(gain: float) -> Action:
        return Action("none", gain)

    def gain_at(self, now: float) -> float:
        if self._pending_since is not None:
            return self.DUCK_GAIN
        if self._resume_started is None:
            return 1.0
        progress = min(1.0, max(0.0, (now - self._resume_started) / self.RESUME_DURATION))
        return self.DUCK_GAIN + (1.0 - self.DUCK_GAIN) * progress

    def on_voice_onset(self, now: float) -> Action:
        self._duck_times = [t for t in self._duck_times if now - t < self.BUDGET_WINDOW]
        if self._pending_since is not None or now < self._cooldown_until:
            return self._none(self.gain_at(now))
        if len(self._duck_times) >= self.BUDGET_COUNT:
            self._cooldown_until = now + self.COOLDOWN
            self._duck_times.clear()
            return self._none(self.gain_at(now))
        self._pending_since = now
        self._voice_started = now
        self._resume_started = None
        self._duck_times.append(now)
        return Action("duck", self.DUCK_GAIN)

    def on_confirm(self, now: float, allow_flush: bool = True) -> Action:
        if not allow_flush:
            return self._resume(now, "resumed_echo")
        if self._pending_since is None or now - self._pending_since > self.CONFIRM_WINDOW:
            return self._flush(now)
        self._pending_since = None
        self._voice_started = None
        self._resume_started = None
        return Action("flush", 0.0, "stopped")

    def tick(self, now: float) -> Action:
        if self._pending_since is None or now - self._pending_since < self.CONFIRM_WINDOW:
            return self._none(self.gain_at(now))
        return self._resume(now, "resumed_noise")

    def on_voice_end(self, now: float, reason: str | None = None) -> Action:
        if self._pending_since is None:
            return self._none(self.gain_at(now))
        duration = now - (self._voice_started if self._voice_started is not None else self._pending_since)
        outcome = "resumed_noise" if duration < self.SHORT_VOICE else {
            "reaction": "resumed_reaction",
            "echo": "resumed_echo",
        }.get(reason, "resumed_noise")
        return self._resume(now, outcome)

    def _resume(self, now: float, outcome: str) -> Action:
        if self._pending_since is None:
            return self._none(self.gain_at(now))
        self._pending_since = None
        self._voice_started = None
        self._resume_started = now
        return Action("resume", 1.0, outcome)

    def _flush(self, now: float) -> Action:
        self._pending_since = None
        self._voice_started = None
        self._resume_started = None
        return Action("flush", 0.0, "stopped")
