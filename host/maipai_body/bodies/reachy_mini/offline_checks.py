"""Slice 3: offline basics checks over fake event lists from a disconnected Home.

Pure functions only: no I/O, no threads, no clocks. Each check returns the string
"pass" or a plain reason describing what went wrong. Events are dicts with at least
a "t" key (seconds since playback start) plus a "type". The design section behind
these checks is docs/design/reachy-experience/attention-and-local-processing-design.md,
"Offline and privacy": without Home the body keeps ducking, stop/wake, settings,
sleep, volume, cached gestures and anonymous face continuity, shows the
disconnection once while respecting quiet hours, and never switches to Stock by
itself.
"""

from __future__ import annotations


def _fmt(value: float) -> str:
    return f"{value:g}"


def _disconnect_t(events):
    """Time of the first home disconnect, or None."""
    return next((e["t"] for e in events if e.get("type") == "home_disconnect"), None)


def check_reflexes_after_disconnect(events, *, stop_limit: float, wake_limit: float) -> str:
    """Stop and wake still act within their limits after Home drops mid speech."""
    disc = _disconnect_t(events)
    if disc is None:
        return "no home disconnect in playback"
    onsets = [e["t"] for e in events if e.get("type") == "speech_onset" and e["t"] < disc]
    if not onsets:
        return f"no speech running when Home disconnected at {_fmt(disc)}"
    stops = [e["t"] for e in events if e.get("type") == "stop" and e["t"] >= disc]
    if not stops:
        return f"no stop command after disconnect at {_fmt(disc)}"
    motions = [(e["t"], e.get("active")) for e in events if e.get("type") == "motion"]
    for stop in stops:
        halted = next((t for t, active in motions if t >= stop and not active), None)
        if halted is None:
            return f"motion never halted after stop at {_fmt(stop)}"
        delay = halted - stop
        if delay > stop_limit:
            return f"stop took {_fmt(delay)} to halt motion, limit {_fmt(stop_limit)}"
    wakes = [e["t"] for e in events if e.get("type") == "wake" and e["t"] >= disc]
    if not wakes:
        return f"no wake command after disconnect at {_fmt(disc)}"
    awakes = [e["t"] for e in events if e.get("type") == "motors_awake" and e.get("awake")]
    for wake in wakes:
        awake_at = next((t for t in awakes if t >= wake), None)
        if awake_at is None:
            return f"motors never reported awake after wake at {_fmt(wake)}"
        delay = awake_at - wake
        if delay > wake_limit:
            return f"wake took {_fmt(delay)} to reach the motors, limit {_fmt(wake_limit)}"
    return "pass"


def check_offline_commands_work(events) -> str:
    """Volume and sleep commands issued while offline still take effect."""
    disc = _disconnect_t(events)
    if disc is None:
        return "no home disconnect in playback"
    offline = [e for e in events if e["t"] >= disc]
    volumes = [e for e in offline if e.get("type") == "volume_set"]
    if not volumes:
        return f"no volume command after disconnect at {_fmt(disc)}"
    expected = volumes[-1].get("value")
    read = next(
        (e for e in offline if e.get("type") == "volume_read" and e["t"] >= volumes[-1]["t"]),
        None,
    )
    if read is None:
        return f"no volume read back after the command at {_fmt(volumes[-1]['t'])}"
    if read.get("value") != expected:
        return (
            f"volume came back as {_fmt(read.get('value'))} after the command, "
            f"expected {_fmt(expected)}"
        )
    sleeps = [e["t"] for e in offline if e.get("type") == "sleep"]
    if not sleeps:
        return f"no sleep command after disconnect at {_fmt(disc)}"
    asleep_at = next(
        (
            e["t"]
            for e in offline
            if e.get("type") == "motors_asleep" and e.get("asleep") and e["t"] >= sleeps[0]
        ),
        None,
    )
    if asleep_at is None:
        return f"sleep never reached the motors after the command at {_fmt(sleeps[0])}"
    return "pass"


def check_no_network_send_after_disconnect(events) -> str:
    """Nothing leaves the robot over the network after Home drops."""
    disc = _disconnect_t(events)
    if disc is None:
        return "no home disconnect in playback"
    offline_sends = [e for e in events if e.get("type") == "net_send" and e["t"] >= disc]
    if offline_sends:
        sends = [e["t"] for e in offline_sends]
        target = offline_sends[0].get("target", "?")
        return (
            f"network send at {_fmt(sends[0])} to {target} happened after disconnect at "
            f"{_fmt(disc)}"
        )
    flushes = [e for e in events if e.get("type") == "queue_flush" and e["t"] >= disc]
    if flushes:
        items = flushes[0].get("items", 0)
        return f"deferred upload of {_fmt(items)} items ran after disconnect at {_fmt(disc)}"
    return "pass"


def check_disconnection_shown_once(events) -> str:
    """The disconnection is shown exactly once and not swallowed by quiet hours."""
    disc = _disconnect_t(events)
    if disc is None:
        return "no home disconnect in playback"
    notices = [
        e
        for e in events
        if e.get("type") == "notice" and e.get("kind") == "disconnected" and e["t"] >= disc
    ]
    if not notices:
        return f"the disconnection was never shown after disconnect at {_fmt(disc)}"
    if len(notices) > 1:
        return f"shown {len(notices)} times, expected once"
    quiet = notices[0].get("quiet")
    if quiet is None:
        return (
            f"quiet state unknown when the notice ran at {_fmt(notices[0]['t'])}, "
            "hold it until refreshed"
        )
    if quiet:
        return (
            f"notice ran during quiet hours at {_fmt(notices[0]['t'])} "
            "instead of waiting for quiet to end"
        )
    return "pass"


def check_stock_never_selected_by_body(events) -> str:
    """Only an explicit user action may put the body on the Stock profile."""
    activations = [e for e in events if e.get("type") == "profile_active"]
    if not activations:
        return "no profile activation in playback"
    user_actions = {e.get("action") for e in events if e.get("type") == "user_action"}
    for activation in activations:
        if activation.get("profile") != "stock":
            continue
        if "select_stock" in user_actions:
            continue
        return f"body selected stock at {_fmt(activation['t'])} with no user action"
    return "pass"
