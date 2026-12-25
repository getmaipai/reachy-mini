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


# HUM-86: delivering the picture. Home keeps one picture per 4 s per robot and describes one at a time, so a look that meets
# a refusal is retried briefly and then dropped on purpose; the log always says which.
import json as _json
import urllib.error as _urlerror

RETRY_TOO_FAST_S = 5.0      # Home's floor between pictures is 4 s (MIN_FRAME_INTERVAL_MS)
RETRY_BUSY_S = 6.0          # Home is describing another picture or running a chat turn
RETRY_DOWN_S = 5.0          # Home is restarting or being shipped
MAX_RETRIES = 3             # after about 15 s the person has looked elsewhere: the picture is old, so it is dropped
_WAITS = {"too_fast": RETRY_TOO_FAST_S, "busy": RETRY_BUSY_S}


def direction(yaw):
    """Words for a yaw in degrees (positive is the robot's left)."""
    return f"{'left' if yaw > 0 else 'right'} ({abs(yaw):.0f} deg)"


def followed_line(yaw):
    return f"shared look: followed to the {direction(yaw)}"


def _reason(exc):
    """What went wrong, in a few words with no picture content: the Home code, the HTTP status or the connection error."""
    if isinstance(exc, _urlerror.HTTPError):
        try:
            code = _json.loads(exc.read()).get("code", "")
        except (OSError, ValueError, AttributeError):
            code = ""
        return code or f"HTTP {exc.code}", exc.code
    inner = getattr(exc, "reason", None) or exc
    return f"Home unreachable: {inner}", None


def deliver_shared_look(post, stopping, yaw, log):
    """Send one look through post() (it raises on failure). Returns "sent", "dropped" or "stopped". Logs each step with `log`."""
    for attempt in range(MAX_RETRIES + 1):
        try:
            post()
        except (OSError, ValueError) as exc:
            why, status = _reason(exc)
            if status in (400, 401, 403, 404, 413, 415) or (status is not None and status not in (429, 503) and status < 500):
                log(f"shared look: dropped ({why}); sending it again would be refused the same way")
                return "dropped"
            if attempt == MAX_RETRIES:
                log(f"shared look: dropped ({why}); gave up after {MAX_RETRIES} retries, the look is too old to be useful")
                return "dropped"
            pause = _WAITS.get(why, RETRY_DOWN_S)
            log(f"shared look: retry {attempt + 1} in {pause:.0f} s ({why})")
            if stopping.wait(pause):
                return "stopped"
            continue
        log(f"shared look: sent (looked {direction(yaw)})")
        return "sent"
    return "dropped"
