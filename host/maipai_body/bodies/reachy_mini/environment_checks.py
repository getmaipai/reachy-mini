"""Slice 6: environment checks over timed event lists.

Pure functions only: no I/O, threads or clocks. Each check returns "pass" or a plain
reason. Events are dictionaries with a "t" timestamp in seconds and a "type". The
checks cover the Environment and phone behavior section of the attention design.
"""

from __future__ import annotations


def _fmt(value: float) -> str:
    return f"{value:g}"


def _of(events, type_: str):
    return [event for event in events if event.get("type") == type_]


def check_reflex_cooldown_of_thirty_seconds(events, *, cooldown: float = 30.0) -> str:
    """Ensure startle reflexes have sound evidence and obey the cooldown."""
    last: float | None = None
    for reflex in _of(events, "reflex") + _of(events, "startle"):
        sound = next(
            (event for event in reversed(events) if event.get("type") == "sound"
             and event["t"] <= reflex["t"]),
            None,
        )
        if sound is None:
            return f"no sound evidence before reflex at {_fmt(reflex['t'])}"
        if last is not None:
            gap = reflex["t"] - last
            if gap < cooldown:
                return (
                    f"reflex at {_fmt(reflex['t'])} came {_fmt(gap)} after the previous one, "
                    f"cooldown of {_fmt(cooldown)} s"
                )
        last = reflex["t"]
    return "pass"


def check_one_question_per_ten_minutes(events, *, window: float = 600.0) -> str:
    """Ensure questions are separated by at least ten minutes."""
    questions = _of(events, "question")
    for earlier, later in zip(questions, questions[1:]):
        gap = later["t"] - earlier["t"]
        if gap < window:
            return (
                f"second question at {_fmt(later['t'])} came {_fmt(gap)} after the first, "
                f"limit one per {_fmt(window / 60)} minutes"
            )
    return "pass"


def check_habituation_recovers_after_quiet_minutes(
    events, *, quiet_minutes: float = 10.0
) -> str:
    """Check matching class/direction reactions diminish and recover after quiet."""
    sounds = _of(events, "sound")
    reflexes = _of(events, "reflex") + _of(events, "startle")
    pairs = []
    for reflex in reflexes:
        sound = next(
            (event for event in reversed(sounds) if event["t"] <= reflex["t"]), None
        )
        if sound is not None:
            pairs.append((sound, reflex))
    if len(pairs) < 2:
        return "need at least two sounds and reflexes to judge habituation"

    reduced_at: float | None = None
    recovered_at: float | None = None
    previous: dict[tuple[object, object], float] = {}
    for sound, reflex in pairs:
        key = (sound.get("cls", sound.get("class")), sound.get("direction"))
        strength = reflex.get("strength", 1.0)
        if key in previous and strength < previous[key]:
            reduced_at = reflex["t"]
        elif key in previous and reduced_at is not None and strength >= previous[key]:
            recovered_at = reflex["t"]
        previous[key] = strength
    if reduced_at is None:
        return "reaction never reduced across repeated same class and direction events"

    starts = [event["t"] for event in _of(events, "quiet_period_start")]
    ends = [event["t"] for event in _of(events, "quiet_period_end")]
    required = quiet_minutes * 60
    qualified_end = next(
        (end for start in starts for end in ends if end - start >= required), None
    )
    if qualified_end is None:
        return f"no quiet period of {_fmt(quiet_minutes)} minutes logged"
    if recovered_at is None or recovered_at < qualified_end:
        return f"reaction never recovered after {_fmt(quiet_minutes)} quiet minutes"
    return "pass"


def check_source_gating_for_tv_and_self_playback(events) -> str:
    """Ensure known TV and self-playback sound reflexes are suppressed."""
    known = {
        event.get("source")
        for event in _of(events, "source_state")
        if event.get("known") and event.get("source") in {"tv", "self_playback"}
    }
    for sound in _of(events, "sound"):
        source = sound.get("source")
        if source not in known:
            continue
        response = next(
            (
                event for event in events
                if event.get("type") in {"reflex", "startle"}
                and event["t"] >= sound["t"]
            ),
            None,
        )
        if response is not None and not response.get("suppressed"):
            return f"known {source} source ran an unsuppressed reflex at {_fmt(response['t'])}"
    return "pass"


def check_quiet_hours_suppress_ambient_output(events) -> str:
    """Ensure turns, startles and questions are suppressed during quiet hours."""
    windows: list[tuple[float, float]] = []
    active_at: float | None = None
    for state in _of(events, "quiet_hours"):
        if state.get("active") and active_at is None:
            active_at = state["t"]
        elif not state.get("active") and active_at is not None:
            windows.append((active_at, state["t"]))
            active_at = None
    if active_at is not None:
        windows.append((active_at, float("inf")))
    if not windows:
        return "no quiet hours window in playback"

    actions = [
        (event, "ambient turn") for event in _of(events, "turn")
    ] + [(event, "question") for event in _of(events, "question")]
    actions += [
        (event, "startle") for event in _of(events, "startle")
    ]
    actions += [
        (event, "startle") for event in _of(events, "reflex")
        if event.get("kind") == "startle"
    ]
    for event, label in actions:
        if any(start <= event["t"] <= end for start, end in windows):
            if not event.get("suppressed"):
                return f"{label} at {_fmt(event['t'])} ran during quiet hours without suppression"
    return "pass"


def check_object_detection_is_request_only(events) -> str:
    """Ensure general object detection runs only on request."""
    modes = {
        event.get("name"): event.get("mode") for event in _of(events, "detector_config")
    }
    narrow = {"person", "raised_hand", "pet"}
    for run in _of(events, "detection_run"):
        name = run.get("name")
        mode = modes.get(name)
        if mode is None and name not in narrow:
            return f"no detector config for {name}, expected request-only"
        if name not in narrow and mode != "request_only":
            return f"detector {name} mode was {mode}, expected request-only"
        if name not in narrow and not run.get("requested"):
            return f"object detection ran without a request at {_fmt(run['t'])}"
    return "pass"
