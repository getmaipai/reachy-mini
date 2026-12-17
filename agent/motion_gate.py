"""The one gate every move passes: head, antenna and body moves, wake_up, goto_sleep and motors on.

Limits are the ones home_body.py already uses: the head limits (YAW_LIMIT_DEG, pitch -30 to 25) and the fastest sweep it plans
(SCAN_DEG_PER_S). Acceleration is derived from them: reach that speed in MOVE_SETTLE_S. A move that would exceed a limit is
stretched in time, never refused for being fast. A move while the robot is held or lying down (the handling flag) is refused with
MoveRefused. Motors off is always allowed (it is the safe direction). Motors on and wake_up each keep MOTOR_GAP_S between them.

The hard limit on every actuator is not here: it is governed_daemon.py inside Pollen's daemon, which every program's motor write
passes (governor.sh installs it). This gate times the kit's own moves to fit it, and refuses to move when it is missing.
"""
import math
import os
import subprocess
import time

MARGIN_DEG = 10.0               # stay this far inside every mechanical limit
BODY_YAW_MAX_DEG, HEAD_TO_BODY_MAX_DEG = 160.0, 65.0      # the stock kinematics limits (docs/dev/stock-robot/hardware.md)
BODY_YAW_LIMIT_DEG = BODY_YAW_MAX_DEG - MARGIN_DEG
HEAD_TO_BODY_LIMIT_DEG = HEAD_TO_BODY_MAX_DEG - MARGIN_DEG
# Facing is body plus head, which reaches 225 degrees, but a head angle past 180 wraps round to the other side: 180 less the margin.
YAW_LIMIT_DEG = min(180.0, BODY_YAW_MAX_DEG + HEAD_TO_BODY_MAX_DEG) - MARGIN_DEG
PITCH_MIN_DEG, PITCH_MAX_DEG = -30.0, 25.0
SCAN_DEG_PER_S = 75.0
MOVE_SETTLE_S = 0.6
TURN_DEG_PER_S = 90.0           # the rate home_body.py's turn_to asks for; the ceiling below stretches it
MIN_TURN_S = 0.6
CEILING_DEG_PER_S = 60.0        # the one hard speed ceiling, head and body, whoever asks: nothing turns faster than this (owner, 2026-12-16; 30 felt too slow)
CEILING_MAX_TICK_S = 0.1        # a stalled loop is counted as this long at most, so a pause never buys a big step
CEILING_LEAD_DEG = 10.0         # the target may run this far ahead of the measured pose (motor lag, a head that rests off its target)
CEILING_REBASE_DEG = 30.0       # further apart than this, something else moved the robot: start again from the measured pose
MAX_DEG_PER_S = CEILING_DEG_PER_S  # planned moves (goto, queued moves) average at most two thirds of this: their soft start peaks at 1.5 times the average
MAX_ACCEL_DEG_S2 = TURN_DEG_PER_S / (MIN_TURN_S / 2)    # full speed within half the shortest turn: 45 degrees in about 0.95 s
MOTOR_GAP_S = 10.0              # between two motors-on or wake_up calls, so a bad sensor cannot make the robot flap
BACKEND = "/venvs/mini_daemon/lib/python3.12/site-packages/reachy_mini/daemon/backend/robot/backend.py"
GOVERNOR_MARK = "# maipai-agent motion governor"

GOTO, WAKE_UP, SLEEP, ENABLE, DISABLE = ("/api/move/goto", "/api/move/play/wake_up", "/api/move/play/goto_sleep",
                                        "/api/motors/set_mode/enabled", "/api/motors/set_mode/disabled")


class MoveRefused(Exception):
    pass


def plan_duration(start_deg, end_deg, duration):
    """The shortest time at or above `duration` that keeps this move within the speed and acceleration limits.

    The soft start and stop (smoothstep) peaks at 1.5 times the average speed and 6 times distance over time squared."""
    dist = abs(end_deg - start_deg)
    if dist == 0:
        return duration
    return max(duration, 1.5 * dist / MAX_DEG_PER_S, (6 * dist / MAX_ACCEL_DEG_S2) ** 0.5)


def governed(path=BACKEND):
    """True when the daemon carries the motion governor. A computer with no daemon installed has nothing to check."""
    if not os.path.exists(path):
        return True
    with open(path, encoding="utf-8") as f:
        return GOVERNOR_MARK in f.read()


def clamp(yaw, pitch):
    return max(-YAW_LIMIT_DEG, min(YAW_LIMIT_DEG, yaw)), max(PITCH_MIN_DEG, min(PITCH_MAX_DEG, pitch))


def conversation_running(run=subprocess.run):
    """True while the kit's body helper is up: it streams head targets, so no other program may move the head."""
    try:
        return run(["pgrep", "-f", "maipai-agent/home_bod[y].py"], capture_output=True, timeout=5).returncode == 0
    except Exception:
        return False


def pose_yaw_pitch(pose):
    """(yaw, pitch) in degrees of a 4x4 head pose."""
    return (math.degrees(math.atan2(pose[1][0], pose[0][0])), math.degrees(math.asin(max(-1.0, min(1.0, -pose[2][0])))))


def travel_seconds(head_from, head_to, body_from, body_to, pitch_from=0.0, pitch_to=0.0, floor=1.0):
    """How long one head-and-body goto takes: the largest travel sets it, under the speed and acceleration limits."""
    return max(floor, plan_duration(head_from, head_to, floor), plan_duration(body_from, body_to, floor),
               plan_duration(pitch_from, pitch_to, floor))


def goto_from_here(robot, create_head_pose, yaw, pitch, sleep=time.sleep, head_alone_deg=0.0):
    """One slow goto of head and body to yaw and pitch (degrees), timed from where the robot really is. Returns where it went.

    For the programs that move the robot themselves (the look-around, the recorded sweep), never while a conversation is awake."""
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


class SpeedCeiling:
    """The last word on speed: each target sent to the robot is at most CEILING_DEG_PER_S times the time since the last one away.

    It ramps from the last target it let through, held to within the axis's lead of the measured pose. The lead is kept, never
    thrown away: a head that rests 9 degrees off its target needs that much lead to arrive at all (starting again from the
    measured pose on every tick made the pitch run away, 2026-12-16). More than CEILING_REBASE_DEG apart means another program
    moved the head, a goto ended or the link came back: then it starts again from the measured pose, so an old target never
    snaps the head back. Axes are plain degrees, in any fixed order (home_body.py uses head yaw, head pitch, body yaw)."""

    def __init__(self, clock=time.monotonic, max_dps=CEILING_DEG_PER_S, leads=None):
        self.clock, self.max_dps, self.leads = clock, max_dps, leads
        self.last, self.at = None, None

    def step(self, targets, measured):
        """The targets to send now, given what is asked and where the robot is. None in targets passes through as None."""
        now = self.clock()
        dt = 0.0 if self.at is None else max(0.0, min(CEILING_MAX_TICK_S, now - self.at))
        self.at = now
        room = self.max_dps * dt
        last = self.last or [None] * len(targets)
        leads = self.leads or [CEILING_LEAD_DEG] * len(targets)
        out = []
        for target, sent, real, lead in zip(targets, last, measured, leads):
            if target is None:
                out.append(None)
                continue
            if sent is None or abs(sent - real) > CEILING_REBASE_DEG:
                base = real
            else:
                base = max(real - lead, min(real + lead, sent))
            out.append(base + max(-room, min(room, target - base)))
        self.last = [o if o is not None else s for o, s in zip(out, last)]
        return out


class Gate:
    def __init__(self, send, blocked=lambda: False, clock=time.monotonic, pose=lambda: (0.0, 0.0), governed=governed):
        self.send, self.blocked, self.clock, self.pose = send, blocked, clock, pose
        self.governed = governed
        self._last = {}

    def _spaced(self, kind):
        now = self.clock()
        prev = self._last.get(kind)
        if prev is not None and now - prev < MOTOR_GAP_S:
            raise MoveRefused(f"{kind} was sent {now - prev:.0f} s ago; the gate lets {MOTOR_GAP_S:g} s pass between two. The robot keeps its present state.")
        self._last[kind] = now

    def call(self, path, body=None, timeout=30):
        if path == DISABLE:
            return self.send(path, body, timeout)
        if path in (GOTO, WAKE_UP, SLEEP, ENABLE) and not self.governed():
            raise MoveRefused(f"{path} refused: the motion governor is not in the daemon, so its speed is not limited. Run install.sh again.")
        if path in (GOTO, WAKE_UP, SLEEP, ENABLE) and self.blocked():
            raise MoveRefused(f"{path} refused: the robot is held or lying down. It moves again when it is set down.")
        if path == ENABLE:
            self._spaced("enable")
        elif path == WAKE_UP:
            self._spaced("wake_up")
        elif path == GOTO and body:
            body = dict(body)
            duration = body.get("duration", 1.0)
            if body.get("head_pose") is not None:
                pose = dict(body["head_pose"])
                cur_yaw, cur_pitch = self.pose()          # degrees; the daemon's goto body is in radians
                yaw, pitch = clamp(math.degrees(pose.get("yaw", 0.0)), math.degrees(pose.get("pitch", 0.0)))
                pose["yaw"], pose["pitch"] = math.radians(yaw), math.radians(pitch)
                body["head_pose"] = pose
                duration = max(plan_duration(cur_yaw, yaw, duration), plan_duration(cur_pitch, pitch, duration))
            # Where the body and antennas are is not known here, so each is timed as if it starts from the middle.
            far = list(body.get("antennas") or []) + ([body["body_yaw"]] if body.get("body_yaw") is not None else [])
            for angle in far:
                duration = max(duration, plan_duration(0.0, math.degrees(angle), duration))
            body["duration"] = duration
        return self.send(path, body, timeout)
