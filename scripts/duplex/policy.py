"""Slice 1 experimental trace controller, not imported by the host or the agent."""
import math
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Evidence:
    t: float
    voiced: bool
    level_db: float
    boundary: bool = False
    stop: bool = False


@dataclass(frozen=True)
class State:
    t: float = 0.0
    onset: float | None = None
    quiet: float = 0.0
    pressure: float = 0.0
    baseline: float = -60.0
    pace: float = 1.0
    yielded: bool = False
    terminal: bool = False
    pending: bool = False


@dataclass(frozen=True)
class Action:
    t: float
    event: str = 'play'
    pace: float = 1.0
    gain: float = 1.0
    pending: bool = False


def step(state: State, evidence: Evidence, mode: str = 'graded') -> tuple[State, Action]:
    """One monotonic observation in, an immutable state and playback target out.

    300 ms of wait-and-see, then a leaky pressure integrator. Constants are
    listening hypotheses, not qualified endpoint thresholds. Unknown speakers
    get slowing only, never a competitive effort increase. Gain is always one
    in graded mode. A renderer substitutes a spoken ellipsis at a word start.
    """
    e, s = evidence, state
    dt = e.t - s.t
    if not math.isfinite(e.t) or not math.isfinite(e.level_db) or not 0 < dt <= .2:
        raise ValueError('Trace time is invalid; supply finite increasing ticks at most 200 ms apart')
    if mode not in ('graded', 'stop', 'duck'):
        raise ValueError('Unknown policy; choose graded, stop, or duck')
    if s.terminal:
        return replace(s, t=e.t), Action(e.t, 'hold')
    if e.stop or (mode == 'stop' and e.voiced):
        return replace(s, t=e.t, terminal=True, pending=False), Action(e.t, 'stop')
    if mode != 'graded':
        return replace(s, t=e.t), Action(e.t, gain=.25 if e.voiced and mode == 'duck' else 1)

    onset = s.onset
    quiet = 0 if e.voiced else s.quiet + dt
    baseline = s.baseline
    if e.voiced and onset is None:
        onset, baseline = e.t - dt, e.level_db
    age = 0 if onset is None else e.t - onset
    # Level rises modulate pressure continuously, with a cap against shouting.
    trend = max(-.3, min(.5, (e.level_db - baseline) / 20))
    pressure = s.pressure
    if e.voiced and age > .3:
        pressure += dt * (1 + trend - .6 * pressure)
    elif not e.voiced:
        pressure = max(0, pressure - dt * 2.5)
    target = 1 - .08 * min(1, pressure / .35)
    pace = s.pace + (target - s.pace) * min(1, dt / .15)
    if abs(1 - pace) < .0001:
        pace = 1.0
    pending = e.voiced and pressure >= .30 and not s.yielded
    event, yielded, terminal = 'play', s.yielded, False
    if yielded:
        event = 'hold'
        if age >= 2.5 and e.voiced:
            event, terminal = 'drop', True
        elif quiet >= .55:
            event, yielded, onset, pressure = 'resume', False, None, 0.0
    elif pending and e.boundary:
        event, yielded, pending = 'trail', True, False
    if not yielded and quiet >= .55:
        onset = None
    next_state = State(e.t, onset, quiet, pressure, baseline, pace, yielded, terminal, pending)
    return next_state, Action(e.t, event, pace, 1.0, pending)
