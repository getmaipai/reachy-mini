"""Slice 2: stock parity checks over fake playback event lists.

Pure functions only: no I/O, no threads, no clocks. Each check returns the
string "pass" or a plain reason describing what went wrong. Events are dicts
with at least a "t" key (seconds since playback start) plus a "type".
"""

from __future__ import annotations


def _fmt(value: float) -> str:
    return f"{value:g}"


def check_duck_timing(events, controller, *, duck_limit: float, restore_limit: float) -> str:
    """Volume ducks within duck_limit after each speech onset and restores
    within restore_limit after speech ends."""
    onsets = [e["t"] for e in events if e.get("type") == "speech_onset"]
    if not onsets:
        return "no speech onsets in playback"
    gains = [(e["t"], e["value"]) for e in events if e.get("type") == "gain"]
    ends = [e["t"] for e in events if e.get("type") == "speech_end"]
    ducked = False
    for onset in onsets:
        controller.on_voice_onset(onset)
        target = controller.DUCK_GAIN
        duck_at = next((t for t, v in gains if t >= onset and abs(v - target) < 1e-6), None)
        if duck_at is None:
            return f"duck never reached gain {_fmt(target)} after onset at {_fmt(onset)}"
        ducked = True
        delay = duck_at - onset
        if delay > duck_limit:
            return (
                f"duck took {_fmt(delay)} after onset at {_fmt(onset)}, limit {_fmt(duck_limit)}"
            )
        end = next((t for t in ends if t > onset), None)
        if end is None:
            continue
        full_at = next((t for t, v in gains if t >= end and v >= 0.999), None)
        if full_at is None:
            return f"volume never restored after speech end at {_fmt(end)}"
        restore = full_at - end
        if restore > restore_limit:
            return (
                f"restore took {_fmt(restore)} after speech end at {_fmt(end)}, "
                f"limit {_fmt(restore_limit)}"
            )
    if not ducked:
        return "never ducked"
    return "pass"


def check_face_continuity(samples, *, max_dropout: float) -> str:
    """The same face track keeps gaze through dropouts shorter than max_dropout."""
    if not samples:
        return "no face samples in playback"
    held_any = any(s.get("gaze") for s in samples)
    if not held_any:
        return "never held gaze across the whole playback"
    longest = 0.0
    dropout_start = None
    for s in samples:
        if s.get("gaze"):
            if dropout_start is not None:
                longest = max(longest, s["t"] - dropout_start)
                dropout_start = None
        elif dropout_start is None:
            dropout_start = s["t"]
    if dropout_start is not None:
        longest = max(longest, samples[-1]["t"] - dropout_start)
    if longest > max_dropout:
        return f"dropout lasted {_fmt(longest)}, over limit {_fmt(max_dropout)}"
    return "pass"


def check_gesture_cancellation(events, *, stop_limit: float) -> str:
    """A stop command halts gesture motion within stop_limit."""
    starts = [e["t"] for e in events if e.get("type") == "gesture_start"]
    if not starts:
        return "no gesture started in playback"
    stops = [e["t"] for e in events if e.get("type") == "stop"]
    if not stops:
        return f"no stop command after gesture start at {_fmt(starts[0])}"
    motions = [(e["t"], e.get("active")) for e in events if e.get("type") == "motion"]
    active = [t for t, a in motions if a]
    if not active:
        return f"never reported motion after gesture start at {_fmt(starts[0])}"
    for stop in stops:
        halted = next((t for t, a in motions if t >= stop and not a), None)
        if halted is None:
            return f"motion never halted after stop at {_fmt(stop)}"
        delay = halted - stop
        if delay > stop_limit:
            return f"stop took {_fmt(delay)} to halt motion, limit {_fmt(stop_limit)}"
    return "pass"


def check_settings_persistence(events, key: str) -> str:
    """A saved setting reads back with the same value after a restart event."""
    saved = [e for e in events if e.get("type") == "setting_set" and e.get("key") == key]
    if not saved:
        return f"{key} was never saved during playback"
    restarts = [e["t"] for e in events if e.get("type") == "restart"]
    if not restarts:
        return f"no restart event after saving {key}"
    restart_t = restarts[0]
    expected = saved[-1].get("value")
    read = next(
        (
            e
            for e in events
            if e.get("type") == "setting_read" and e.get("key") == key and e["t"] >= restart_t
        ),
        None,
    )
    if read is None:
        return f"no read of {key} after restart at {_fmt(restart_t)}"
    if read.get("value") != expected:
        return (
            f"{key} came back as {_fmt(read.get('value'))} after restart, "
            f"expected {_fmt(expected)}"
        )
    return "pass"
