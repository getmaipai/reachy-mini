"""The one gate every move passes: head, antenna and body moves, wake_up, goto_sleep and motors on.

Limits are the ones home_body.py already uses: the head limits (YAW_LIMIT_DEG, pitch -30 to 25) and the fastest sweep it plans
(TURN_DEG_PER_S). Acceleration is derived from them: reach that speed in MOVE_SETTLE_S. A move that would exceed a limit is
stretched in time, never refused for being fast. A move while the robot is held or lying down (the handling flag) is refused with
MoveRefused. Motors off is always allowed (it is the safe direction). Motors on and wake_up each keep MOTOR_GAP_S between them.

The hard limit on every actuator is not here: it is governed_daemon.py inside Pollen's daemon, which every program's motor write
passes (governor.sh installs it). This gate times the kit's own moves to fit it, and refuses to move when it is missing.
"""
import glob
import json
import math
import os
import subprocess
import time

from maipai_bot_host import motion_plan as _plan
from maipai_bot_host import motion_policy as _motion_policy
from maipai_bot_host.expression.humane_move import pose_yaw_pitch
from maipai_bot_host.motion_plan import MoveRefused  # noqa: F401  (the kit and its tests read it here)

import daemon_link

MARGIN_DEG = 10.0               # stay this far inside every mechanical limit
BODY_YAW_MAX_DEG, HEAD_TO_BODY_MAX_DEG = 160.0, 65.0      # the stock kinematics limits (docs/dev/stock-robot/hardware.md)
BODY_YAW_LIMIT_DEG = BODY_YAW_MAX_DEG - MARGIN_DEG
HEAD_TO_BODY_LIMIT_DEG = HEAD_TO_BODY_MAX_DEG - MARGIN_DEG
# Facing is body plus head, which reaches 225 degrees, but a head angle past 180 wraps round to the other side: 180 less the margin.
YAW_LIMIT_DEG = min(180.0, BODY_YAW_MAX_DEG + HEAD_TO_BODY_MAX_DEG) - MARGIN_DEG
PITCH_MIN_DEG, PITCH_MAX_DEG = -30.0, 25.0
MOVE_SETTLE_S = 0.6
TURN_DEG_PER_S = 90.0           # the rate home_body.py's turn_to asks for; the ceiling below stretches it
MIN_TURN_S = 0.6
CEILING_DEG_PER_S = 120.0       # the one hard speed ceiling, head and body, whoever asks (owner, 2026-12-20; 30, then 60, felt too slow)
CEILING_MAX_TICK_S = 0.1        # a stalled loop is counted as this long at most, so a pause never buys a big step
CEILING_LEAD_DEG = 10.0         # the target may run this far ahead of the measured pose (motor lag, a head that rests off its target)
CEILING_REBASE_DEG = 30.0       # further apart than this, something else moved the robot: start again from the measured pose
MAX_DEG_PER_S = CEILING_DEG_PER_S  # planned moves (goto, queued moves) average at most two thirds of this: their soft start peaks at 1.5 times the average
MAX_ACCEL_DEG_S2 = TURN_DEG_PER_S / (MIN_TURN_S / 2)    # full speed within half the shortest turn: 45 degrees in about 0.95 s
MOTOR_GAP_S = 10.0              # between two motors-on or wake_up calls, so a bad sensor cannot make the robot flap
VENV = daemon_link.DAEMON_VENV     # where Pollen's daemon lives; its Python version is not fixed, so the backend is looked for
GOVERNOR_MARK = "# maipai-agent motion governor"
BACKEND_SUFFIX = "reachy_mini/daemon/backend/robot/backend.py"

GOTO, WAKE_UP, SLEEP, ENABLE, DISABLE = ("/api/move/goto", "/api/move/play/wake_up", "/api/move/play/goto_sleep",
                                        "/api/motors/set_mode/enabled", "/api/motors/set_mode/disabled")


def plan_duration(start_deg, end_deg, duration):
    """The shortest time at or above `duration` that keeps this move within the speed and acceleration limits (commons motion_plan)."""
    return _plan.plan_duration(start_deg, end_deg, duration, max_deg_per_s=MAX_DEG_PER_S, max_accel_deg_s2=MAX_ACCEL_DEG_S2)


BEAT_FILE = os.environ.get("AGENT_GOVERNOR_BEAT", "/tmp/maipai-governor.json")
BEAT_MAX_AGE_S = 5.0            # the daemon's motor loop writes it every second


def find_backend(venv=VENV):
    """Where Pollen's motor backend is on this computer: AGENT_BACKEND when it is set, else the installed package of whatever Python the
    daemon venv carries, else the newest one by name."""
    override = os.environ.get("AGENT_BACKEND", "").strip()
    if override:
        return override
    found = sorted(glob.glob(os.path.join(venv, "lib/python3.*/site-packages", BACKEND_SUFFIX)))
    return found[-1] if found else os.path.join(venv, "lib/python3.12/site-packages", BACKEND_SUFFIX)


BACKEND = find_backend()


def governed(path=BACKEND, beat=BEAT_FILE, wall=time.time, venv=VENV):
    """True only when the daemon carries the motion governor AND the governor is running now (a beat no older than BEAT_MAX_AGE_S).
    Fail closed: no beat, a stale one or a daemon without the file means no move is sent. A computer with no daemon has nothing to check."""
    if not os.path.exists(path):
        return not os.path.isdir(venv)      # a venv with no backend file is a broken install: no move until it is patched
    with open(path, encoding="utf-8") as f:
        if GOVERNOR_MARK not in f.read():
            return False
    try:
        with open(beat, encoding="utf-8") as f:
            return abs(wall() - float(json.load(f)["at"])) <= BEAT_MAX_AGE_S
    except (OSError, ValueError, KeyError, TypeError):
        return False


def clamp(yaw, pitch):
    return max(-YAW_LIMIT_DEG, min(YAW_LIMIT_DEG, yaw)), max(PITCH_MIN_DEG, min(PITCH_MAX_DEG, pitch))


def conversation_running(run=subprocess.run):
    """True while the kit's body helper is up: it streams head targets, so no other program may move the head."""
    try:
        return run(["pgrep", "-f", "maipai-agent/home_bod[y].py"], capture_output=True, timeout=5).returncode == 0
    except Exception:
        return False


def travel_seconds(head_from, head_to, body_from, body_to, pitch_from=0.0, pitch_to=0.0, floor=1.0):
    """How long one head-and-body goto takes: the largest travel sets it, under the speed and acceleration limits."""
    return max(floor, plan_duration(head_from, head_to, floor), plan_duration(body_from, body_to, floor),
               plan_duration(pitch_from, pitch_to, floor))


def goto_from_here(robot, create_head_pose, yaw, pitch, sleep=time.sleep, head_alone_deg=0.0, governed=None):
    """One slow goto of head and body to yaw and pitch (degrees), timed from where the robot really is. Returns where it went.

    For the programs that move the robot themselves (the look-around, the recorded sweep), never while a conversation is awake."""
    if not (governed or globals()["governed"])():
        raise MoveRefused(f"the look-around was refused: the motion governor is not running in the daemon (no fresh beat in {BEAT_FILE}). Run install.sh again.")
    yaw, pitch = clamp(yaw, pitch)
    now_yaw, now_pitch = pose_yaw_pitch(robot.get_current_head_pose())
    now_body = math.degrees(robot.get_current_joint_positions()[0][0])
    # The head leads: the body stays where it is unless the turn is more than the head should make alone.
    body = now_body if abs(yaw - now_body) <= head_alone_deg else yaw
    body = max(-BODY_YAW_LIMIT_DEG, min(BODY_YAW_LIMIT_DEG, body))
    seconds = travel_seconds(now_yaw, yaw, now_body, body, now_pitch, pitch)
    robot.goto_target(head=create_head_pose(pitch=pitch, yaw=yaw, degrees=True), body_yaw=math.radians(body), duration=seconds)
    sleep(seconds)                   # harmless if goto_target already waited
    return yaw, pitch


def wait_until_still(get, sleep=time.sleep, limit_s=10.0, every_s=0.5):
    """True once the daemon runs no move (get("/api/move/running") is empty), False if one is still running after limit_s."""
    waited = 0.0
    while True:
        try:
            if not get("/api/move/running"):
                return True
        except Exception:
            return True              # no answer is not a running move; the goto itself will say if the daemon is gone
        if waited >= limit_s:
            return False
        sleep(every_s)
        waited += every_s


class SpeedCeiling(_plan.SpeedCeiling):
    """The last word on speed: the shared ceiling (commons motion_plan) with this robot's limits. Axes are plain degrees (home_body.py
    uses head yaw, head pitch, body yaw)."""

    def __init__(self, clock=time.monotonic, max_dps=CEILING_DEG_PER_S, leads=None):
        super().__init__(max_dps, clock, leads, CEILING_MAX_TICK_S, CEILING_LEAD_DEG, CEILING_REBASE_DEG)


class Gate:
    def __init__(self, send, blocked=lambda: False, clock=time.monotonic, pose=lambda: (0.0, 0.0), governed=governed):
        self.send, self.blocked, self.clock, self.pose = send, blocked, clock, pose
        self.governed = governed
        self._spacing = _plan.MoveSpacing(MOTOR_GAP_S, clock)

    def _spaced(self, kind):
        self._spacing.check(kind)

    def call(self, path, body=None, timeout=30):
        if path == DISABLE:
            return self.send(path, body, timeout)
        if path in (GOTO, WAKE_UP, SLEEP, ENABLE) and not self.governed():
            raise MoveRefused(f"{path} refused: the motion governor is not running in the daemon (no fresh beat in {BEAT_FILE}), so its speed would not be limited and nothing is sent. Run install.sh again; if the daemon was only just restarted, try again in a few seconds.")
        # The shared policy decides; Reachy supplies one fact. blocked() is held, lying down or being felt (handling_watch).
        if path in (GOTO, WAKE_UP, SLEEP, ENABLE) and not _motion_policy.decide(
            _motion_policy.Facts(held=bool(self.blocked())), f"reachy:{path}", now=self.clock(), recent=[]
        )[0]:
            raise MoveRefused(f"{path} refused: the robot is held or lying down. It moves again when it is set down.")
        if path == ENABLE:
            self._spaced("enable")
        elif path == WAKE_UP:
            self._spaced("wake_up")
        elif path == GOTO and body:
            body = dict(body)
            duration = body.get("duration", 1.0)
            if not math.isfinite(duration):
                raise MoveRefused(f"{path} refused: duration {duration} is not a finite number. Send a duration in seconds, for example 2.0.")
            if body.get("head_pose") is not None:
                pose = dict(body["head_pose"])
                for name in ("roll", "pitch", "yaw"):
                    if not math.isfinite(pose.get(name, 0.0)):
                        raise MoveRefused(f"{path} refused: head_pose {name} is {pose.get(name)} instead of a finite angle. Send a number in radians.")
                cur_yaw, cur_pitch = self.pose()          # degrees; the daemon's goto body is in radians
                yaw, pitch = clamp(math.degrees(pose.get("yaw", 0.0)), math.degrees(pose.get("pitch", 0.0)))
                pose["yaw"], pose["pitch"] = math.radians(yaw), math.radians(pitch)
                body["head_pose"] = pose
                duration = max(plan_duration(cur_yaw, yaw, duration), plan_duration(cur_pitch, pitch, duration))
            # Where the body and antennas are is not known here, so each is timed as if it starts from the middle.
            far = list(body.get("antennas") or [])
            for angle in far:
                if not math.isfinite(angle):
                    raise MoveRefused(f"{path} refused: an antenna angle is {angle} instead of a finite number. Send angles in radians.")
            if body.get("body_yaw") is not None:
                if not math.isfinite(body["body_yaw"]):
                    raise MoveRefused(f"{path} refused: body_yaw is {body['body_yaw']} instead of a finite number. Send it in radians.")
                limit = math.radians(BODY_YAW_LIMIT_DEG)
                body["body_yaw"] = max(-limit, min(limit, body["body_yaw"]))
                far.append(body["body_yaw"])
            for angle in far:
                duration = max(duration, plan_duration(0.0, math.degrees(angle), duration))
            body["duration"] = duration
        return self.send(path, body, timeout)


def enable_when_allowed(send, schedule, retry_s=MOTOR_GAP_S + 0.5, tries=2, say=lambda text: None):
    """Switch the motors on for a wake. The gate keeps MOTOR_GAP_S between two enables (2026-12-15: a flapping sensor made ten cycles in
    40 s), so an enable right after another one is refused. A refused wake enable is not dropped, or a lift followed by a wake leaves the
    robot limp while it talks: it is sent again when the gap has passed, at most `tries` times, and the gap itself never shrinks.
    `schedule(seconds, call)` runs the call later (threading.Timer). Returns True when the motors were enabled now."""
    try:
        send()
        return True
    except MoveRefused as ex:
        say(f"could not enable wake motors yet: {ex}" + (f" It is sent again in {retry_s:.0f} s." if tries > 0 else ""))
        if tries > 0:
            schedule(retry_s, lambda: enable_when_allowed(send, schedule, retry_s, tries - 1, say))
        return False


def wake(post, schedule, say=lambda text: None, lift=False, wanted=lambda: True, lifted=lambda: None, tries=2):
    """The one wake of the kit: motors on through enable_when_allowed, and with lift=True the wake move in the same send, so a refused
    wake is sent again whole. `post(path)` is one call to the daemon. `wanted()` is asked at every send, so a retry nobody wants any
    more does nothing. `lifted()` runs after the wake move. Returns True when it was sent now."""
    def send():
        if not wanted():
            return
        post(ENABLE)
        if lift:
            post(WAKE_UP)
            lifted()

    return enable_when_allowed(send, schedule, tries=tries, say=say)
