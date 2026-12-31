"""Two silent body cues for a Home session: notice is a quick glance at the speaker and back, offer turns, tilts the head and holds.

The plan of each cue is the shared `maipai_bot_host.presence.cue_runner`; this file binds Reachy's limits and performs a step."""
import math
import random

import home_body
from maipai_bot_host.presence import cue_runner as _cues
from maipai_bot_host.presence.cue_runner import (  # noqa: F401  (read by home_body and the tests)
    ABOUT_DEG_PER_S, ABOUT_HOLD_S, ABOUT_MIN_S, CUE_GAP_S, CUES, GLANCE_DEG_PER_S, GLANCE_MIN_DEG, GLANCE_MIN_S, GLANCES,
    NOTICE_HOLD_S, OFFER_HOLD_S, OFFER_TILT_DEG, PITCH_MAX_DEG, PITCH_MIN_DEG, RELAX_S, ROLL_LIMIT_DEG, SOUND_GAP_S,
    SOUND_HOLD_S, TILT_AFTER_TURN_S, TILT_S)


NOD_DOWN_DEG = 9.0             # how far a nod dips; unmeasured
NOD_S = 0.35                  # each way
STARTLE_UP_DEG = 9.0          # how far the head lifts at a sound with no direction (a small flinch, not a stare); unmeasured
STARTLE_S = 0.25              # quick up
STARTLE_HOLD_S = 0.5          # held a moment, then eased back twice as slowly
SMILE_TILT_DEG = (6.0, 12.0)  # the smile back is a tilt between these; never more than a wave's. Unmeasured
SMILE_DIFFER_DEG = 2.0        # and at least this unlike the last one
THINK_AWAY_UP_DEG = 3.0       # the thinking glance also lifts a little; unmeasured
THINK_AWAY_S = 0.6            # each way
THINK_HOLD_S = 1.2            # how long the glance rests aside


def bearing_yaw_deg(bearing_rad):
    """Bearing in radians from the robot becomes a head yaw in degrees, or None if the bearing is missing."""
    return _cues.bearing_yaw_deg(bearing_rad, home_body.YAW_LIMIT_DEG)


class CueRunner(_cues.CueRunner):
    """The shared cue planner with this robot's turn limits."""

    def __init__(self):
        super().__init__(_cues.CueLimits(move_settle_s=home_body.MOVE_SETTLE_S, turn_min_deg=home_body.TURN_MIN_DEG))
        self.why = None                 # what asked for the running cue (wave, smile, ponder), for the log line
        self.announced = True           # the running cue's log line was printed
        self.smiled = None              # the tilt of the last smile back
        self.rng = random.Random()

    def start(self, cue, yaw, aim, now, blocked=None, hold=None):
        reason = super().start(cue, yaw, aim, now, blocked, hold)
        if reason is None:
            self.why, self.announced = None, False
        return reason

    def greet(self, aim, now, blocked=None, why="greet"):
        reason = super().greet(aim, now, blocked)
        if reason is None:
            self.why, self.announced = why, False
        return reason

    def smile(self, aim, now, blocked=None):
        """The smile back: the wave's tilt and back, never the same size twice. None when it started, else why not.

        TODO(commons): bot-neutral, move into bot-host cue_runner so StackChan can switch it on."""
        reason = self.greet(aim, now, blocked, why="smile")
        if reason is not None:
            return reason
        low, high = SMILE_TILT_DEG
        tilt = self.rng.uniform(low, high)
        while self.smiled is not None and abs(tilt - self.smiled) < SMILE_DIFFER_DEG:
            tilt = self.rng.uniform(low, high)
        self.smiled = tilt
        (out_at, out), back = self.steps
        self.steps = [(out_at, (out[0], out[1], out[2], tilt, out[4])), back]
        return None

    def think(self, aim, now, away_deg, blocked=None):
        """A short glance aside and back while the brain works, to either side. None when it started, else why not.

        TODO(commons): bot-neutral, move into bot-host cue_runner so StackChan can switch it on."""
        if blocked is not None:
            return blocked
        if self.active():
            return "busy"
        self.kind, self.why, self.announced = "think", None, False
        aside = aim[0] + self.rng.choice((-away_deg, away_deg))
        self.steps = [(now, ("head", aside, aim[1] - THINK_AWAY_UP_DEG, 0.0, THINK_AWAY_S)),
                      (now + THINK_AWAY_S + THINK_HOLD_S, ("head", aim[0], aim[1], 0.0, THINK_AWAY_S))]
        self.busy_until = now + 2 * THINK_AWAY_S + THINK_HOLD_S + 0.5
        return None

    def nod(self, aim, now, blocked=None):
        """A small nod, facing the same way: the head dips and comes back. None when it started, else why not."""
        if blocked is not None:
            return blocked
        if self.active():
            return "busy"
        self.kind, self.why, self.announced = "nod", None, False
        self.steps = [(now, ("head", aim[0], aim[1] + NOD_DOWN_DEG, 0.0, NOD_S)),
                      (now + NOD_S + 0.1, ("head", aim[0], aim[1], 0.0, NOD_S))]
        self.busy_until = now + 2 * NOD_S + 0.6
        return None

    def startle(self, aim, now, blocked=None):
        """A sudden sound with no direction: the head lifts a little and comes back, facing the same way. None when it started, else why not.

        TODO(commons): bot-neutral, move into bot-host cue_runner with a `startle` cue so StackChan can switch it on."""
        if blocked is not None:
            return blocked
        if self.active():
            return "busy"
        self.kind, self.why, self.announced = "startle", None, False
        self.steps = [(now, ("head", aim[0], aim[1] - STARTLE_UP_DEG, 0.0, STARTLE_S)),
                      (now + STARTLE_S + STARTLE_HOLD_S, ("head", aim[0], aim[1], 0.0, 2 * STARTLE_S))]
        self.busy_until = now + 3 * STARTLE_S + STARTLE_HOLD_S + 0.5
        return None


def head_only(robot, manager, yaw, pitch, roll, duration):
    """Move only the head and leave the body where it is. Returns the (yaw, pitch) actually asked for."""
    from reachy_mini_conversation_app.dance_emotion_moves import GotoQueueMove
    from reachy_mini.utils import create_head_pose
    pose = robot.get_current_head_pose()
    joints = robot.get_current_joint_positions()
    antennas, body_yaw = joints[1], joints[0][0]
    body_deg = math.degrees(body_yaw)
    yaw = max(body_deg - home_body.NECK_MAX_DEG, min(body_deg + home_body.NECK_MAX_DEG, yaw))
    yaw = max(-home_body.YAW_LIMIT_DEG, min(home_body.YAW_LIMIT_DEG, yaw))
    pitch = max(PITCH_MIN_DEG, min(PITCH_MAX_DEG, pitch))
    roll = max(-ROLL_LIMIT_DEG, min(ROLL_LIMIT_DEG, roll))
    target = create_head_pose(0, 0, 0, roll, pitch, yaw, degrees=True)
    now_yaw, now_pitch = home_body.humane_move.pose_yaw_pitch(pose)
    # Never quicker than a move that peaks under the governor: a glance asked at 120 degrees a second was cut flat at 60 by it.
    duration = max(duration, home_body.humane_move.glide_seconds(yaw - now_yaw), home_body.humane_move.glide_seconds(pitch - now_pitch))
    manager.clear_move_queue()
    manager.queue_move(home_body.glided(GotoQueueMove)(target_head_pose=target, start_head_pose=pose, target_antennas=antennas,
        start_antennas=antennas, target_body_yaw=body_yaw, start_body_yaw=body_yaw, duration=duration))
    manager.queue_move(GotoQueueMove(target_head_pose=target, start_head_pose=target, target_antennas=antennas,
        start_antennas=antennas, target_body_yaw=body_yaw, start_body_yaw=body_yaw, duration=float("inf")))
    return yaw, pitch


def perform(step, robot, manager):
    """Run one planned step on the robot and return the (yaw, pitch) it ended at."""
    if step[0] == "turn":
        return home_body.move_head(robot, manager, step[1], step[2], step[3], source="cue")
    return head_only(robot, manager, step[1], step[2], step[3], step[4])
