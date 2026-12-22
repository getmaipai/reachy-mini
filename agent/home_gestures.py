"""Two silent body cues for a Home session: notice is a quick glance at the speaker and back, offer turns, tilts the head and holds."""
import math
import home_body

CUES = ("notice", "offer", "relax")
GLANCES = ("sound", "about")      # not Home's cue words: a sound that is not speech, and the robot's own look about the room
NOTICE_HOLD_S = 1.0        # how long the glance stays on the speaker; starting value, unmeasured
OFFER_HOLD_S = 2.0         # how long the offered head tilt is held; starting value, unmeasured
OFFER_TILT_DEG = 12.0      # size of the offered tilt; starting value, unmeasured
ROLL_LIMIT_DEG = 15.0      # most roll allowed in a cue; starting value, unmeasured
PITCH_MIN_DEG, PITCH_MAX_DEG = -30.0, 25.0     # the same limits move_head in home_body uses
CUE_GAP_S = 3.0            # at least this long between the starts of two cues, whatever the hub asks
GLANCE_MIN_DEG = 8.0       # a glance smaller than this cannot be seen
GLANCE_DEG_PER_S = 60.0    # speed of a glance turn; slowed from 120 after the owner saw it snap (2026-12-22)
GLANCE_MIN_S = 0.8         # never snap faster than this even for a small glance (0.4 looked like a snap)
TILT_S = 0.4               # time to get into the offered tilt; starting value, unmeasured
TILT_AFTER_TURN_S = 0.1    # pause after the turn before the tilt; starting value, unmeasured
SOUND_HOLD_S = 2.0         # how long the head stays toward a sound that is not speech (a bark, a door, a crash); unmeasured
SOUND_GAP_S = 1.5          # at least this long between two sound glances
ABOUT_DEG_PER_S = 18.0     # a slow, unhurried look about the room, unlike a glance at a sound; unmeasured
ABOUT_MIN_S = 1.2          # never quicker than this, however small the look
ABOUT_HOLD_S = 2.0         # default time spent looking at what it turned to; the caller varies it
RELAX_S = 0.5              # time to level the head again; starting value, unmeasured


def bearing_yaw_deg(bearing_rad):
    """Bearing in radians from the robot becomes a head yaw in degrees, or None if the bearing is missing."""
    if isinstance(bearing_rad, bool) or not isinstance(bearing_rad, (int, float)):
        return None
    if not math.isfinite(bearing_rad):
        return None
    deg = math.degrees(math.pi / 2 - bearing_rad)
    while deg > 180.0:
        deg -= 360.0
    while deg <= -180.0:
        deg += 360.0
    return max(-home_body.YAW_LIMIT_DEG, min(home_body.YAW_LIMIT_DEG, deg))


class CueRunner:
    """Plans the steps of a cue as (time, step) pairs. It touches no robot; the caller passes now."""

    def __init__(self):
        self.steps = []             # (at_time, step), earliest first
        self.kind = None            # the cue running, or None when nothing is planned
        self.target = 0.0           # the yaw an offer faces
        self.last_start = None      # when the last cue started, None before the first one
        self.busy_until = 0.0       # when the robot should be settled again
        self.rest = (0.0, 0.0)      # where a look about started from, which it returns to

    def active(self):
        """True while steps are still waiting."""
        return len(self.steps) > 0

    def cancel(self):
        """Drop every step left."""
        self.steps = []
        self.kind = None

    def due(self, now):
        """The steps that are due now, in order. Once they are all handed out there is no cue left."""
        ready = [step for at_time, step in self.steps if at_time <= now]
        self.steps = [(at_time, step) for at_time, step in self.steps if at_time > now]
        if not self.steps:
            self.kind = None
        return ready

    def greet(self, aim, now, blocked=None):
        """A small head tilt and back, the robot's own answer to a wave (HUM-95). Not one of Home's cue words."""
        if blocked is not None:
            return blocked
        if self.active():
            return "busy"
        self.kind = "greet"
        self.steps = [(now, ("head", aim[0], aim[1], 12.0, 0.35)), (now + 0.6, ("head", aim[0], aim[1], 0.0, 0.35))]
        self.busy_until = now + 1.1
        return None

    def start(self, cue, yaw, aim, now, blocked=None, hold=None):
        """Plan a cue. Returns None when it started, else a short reason why not."""
        if cue not in CUES and cue not in GLANCES:
            return "unknown cue"
        if cue == "sound" and self.kind == "about":        # a sound outranks a look about; the head comes back to where it rested
            aim = self.rest
            self.cancel()
        if cue in ("sound", "about"):
            return self._glance(cue, yaw, aim, now, blocked, hold)
        if cue == "relax":
            if self.kind != "offer":
                return "nothing to relax"
            self.steps = [(now, ("turn", self.target, aim[1], RELAX_S))]
            self.busy_until = now + 2 * RELAX_S + home_body.MOVE_SETTLE_S
            return None
        if blocked is not None:
            return blocked
        if self.active():
            return "busy"
        if self.last_start is not None and now - self.last_start < CUE_GAP_S:
            return "too soon"
        if cue == "notice":
            if yaw is None:
                return "no bearing"
            if abs(yaw - aim[0]) < GLANCE_MIN_DEG:
                return "already looking"
            d = max(GLANCE_MIN_S, abs(yaw - aim[0]) / GLANCE_DEG_PER_S)
            self.steps = [(now, ("head", yaw, aim[1], 0.0, d)),
                           (now + d + NOTICE_HOLD_S, ("turn", aim[0], aim[1], d))]
            self.busy_until = (now + d + NOTICE_HOLD_S) + 2 * d + home_body.MOVE_SETTLE_S
            self.kind = cue
            self.target = yaw
            self.last_start = now
            return None
        # offer
        target = aim[0] if yaw is None or abs(yaw - aim[0]) < home_body.TURN_MIN_DEG else yaw
        if target != aim[0]:
            d = max(0.6, abs(target - aim[0]) / 90.0)
            tilt_at = now + d + TILT_AFTER_TURN_S
            self.steps = [(now, ("turn", target, aim[1], d)),
                           (tilt_at, ("head", target, aim[1], OFFER_TILT_DEG, TILT_S)),
                           (tilt_at + TILT_S + OFFER_HOLD_S, ("turn", aim[0], aim[1], d))]
        else:
            d = 0.6
            self.steps = [(now, ("head", target, aim[1], OFFER_TILT_DEG, TILT_S)),
                           (now + TILT_S + OFFER_HOLD_S, ("turn", aim[0], aim[1], d))]
        self.busy_until = self.steps[-1][0] + 2 * d + home_body.MOVE_SETTLE_S
        self.kind = cue
        self.target = target
        self.last_start = now
        return None


def _glance(self, cue, yaw, aim, now, blocked, hold):
    """A turn of the head to yaw and, after a hold, back to aim: quick for a sound, slow for a look about the room."""
    if blocked is not None:
        return blocked
    if yaw is None:
        return "no bearing"
    if self.active():
        return "busy"
    gap = SOUND_GAP_S if cue == "sound" else CUE_GAP_S
    if self.last_start is not None and now - self.last_start < gap:
        return "too soon"
    if abs(yaw - aim[0]) < GLANCE_MIN_DEG:
        return "already looking"
    if cue == "sound":
        d, hold = max(GLANCE_MIN_S, abs(yaw - aim[0]) / GLANCE_DEG_PER_S), SOUND_HOLD_S if hold is None else hold
    else:
        d, hold = max(ABOUT_MIN_S, abs(yaw - aim[0]) / ABOUT_DEG_PER_S), ABOUT_HOLD_S if hold is None else hold
    self.steps = [(now, ("head", yaw, aim[1], 0.0, d)),
                  (now + d + hold, ("turn", aim[0], aim[1], d))]
    self.busy_until = now + d + hold + 2 * d + home_body.MOVE_SETTLE_S
    self.kind, self.target, self.last_start, self.rest = cue, yaw, now, (aim[0], aim[1])
    return None


CueRunner._glance = _glance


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
    now_yaw, now_pitch = home_body.facing(pose)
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
