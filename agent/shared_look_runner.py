"""HUM-84: when the person keeps looking off to one side, glance that way and back.

The runner is shared by every bot now: maipai_bot_host.presence.shared_look_runner (head turn from the two eyes and the
nose, the quick pacing, the face reads beside the motion loop, the Home settings). This file keeps the names the agent
and the body helper use. Off until Home turns on robot.follow_gaze, and quiet in quiet hours. Home also gets one
ordinary scene picture tagged with the direction, only while the camera setting is continual. Nothing is kept or
written down here.
"""

from maipai_bot_host.presence.shared_look_runner import (  # noqa: F401  (the agent and its tests read these here)
    EVERY_S,
    GLANCE_DEG,
    HFOV_DEG,
    MAX_YAW_DEG,
    MIN_FACE_PX,
    QUICK_PACING,
    READ_FRESH_S,
    READ_WIDTH,
    SAME_WAY_DEG,
    WANT_S,
    FaceReads,
    FollowGazeSettings,
    SharedLookRunner,
    head_turn,
    shrink,
)

# Home sends one changed setting at a time, so what it said is remembered here. Only stored settings are sent.
_settings = FollowGazeSettings()
_known = _settings._known


def command(values):
    """The line for the body helper after a settings change, or None when the change is about none of this."""
    state = _settings.apply(values) if isinstance(values, dict) else None
    return None if state is None else {"command": "follow_gaze", **state}


def quiet_now(values):
    """Whether the household's quiet hours are on now, from the quiet hours values the agent passed on."""
    from maipai_bot_host.presence.sleep_auto import QuietHours

    global _quiet
    if _quiet is None:
        _quiet = QuietHours()
    _quiet.apply(values)
    return _quiet.active()


_quiet = None
