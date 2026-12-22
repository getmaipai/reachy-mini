"""HUM-84: when the person keeps looking off to one side, glance that way and back.

The robot's own face detector gives the two eyes and the nose; the head turn is plain math on those three points, in
memory, with no extra model. When to glance is the shared policy (maipai_bot_host.presence.shared_look): a held look,
now and then, rarely twice the same way. Off until Home turns on robot.follow_gaze, and quiet in quiet hours. Home
also gets one ordinary scene picture tagged with the direction, only while the camera setting is continual. Nothing is
kept or written down here.
"""

import math
import sys
import threading
import time

HFOV_DEG = 68.75            # the camera's picture width in degrees, as the shared loop uses
MIN_FACE_PX = 40.0          # in the picture as it is read (READ_WIDTH): smaller is too coarse to read a head turn
EVERY_S = 0.25              # at most four reads a second
GLANCE_DEG = 30.0           # how far the head turns toward what they look at
MAX_YAW_DEG = 60.0
SAME_WAY_DEG = 20.0         # another face this close in direction counts as company
# The face detector reads a picture at the size it is given. Measured on the robot at rest, 2026-12-22: 589 ms for the
# camera's 1280x720, 149 ms for 640x360. A face at arm's length is still 60 to 90 pixels wide at this width.
READ_WIDTH = 480
READ_FRESH_S = 0.5          # a read older than this says nothing about where anyone looks now
WANT_S = 0.5                # the motion loop asked for reads this lately, or the detector rests

# Home sends one changed setting at a time, so what it said is remembered here. Only stored settings are sent.
_known = {}
_quiet = None


def command(values):
    """The line for the body helper after a settings change, or None when the change is about none of this."""
    global _quiet
    if not isinstance(values, dict):
        return None
    mine = {k: v for k, v in values.items()
            if k in ("robot.follow_gaze", "robot.vision") or k.startswith("household.quiet_hours.")}
    if not mine:
        return None
    _known.update(mine)
    on = _known.get("robot.follow_gaze") is True and _known.get("robot.vision", "continual") != "none"
    return {"command": "follow_gaze", "on": on, "picture": _known.get("robot.vision", "continual") == "continual",
            "quiet": {k: v for k, v in _known.items() if k.startswith("household.quiet_hours.")}}


def quiet_now(values):
    """Whether the household's quiet hours are on now. A missing shared package counts as quiet."""
    global _quiet
    try:
        if _quiet is None:
            from maipai_bot_host.presence.sleep_auto import QuietHours
            _quiet = QuietHours()
        _quiet.apply(values)
        return _quiet.active()
    except ImportError:
        return True


def head_turn(face, width):
    """(yaw, bearing) in radians, positive toward the right of the picture, or None for a face too small to read.

    yaw is where the head points as the camera sees it, so a face at the edge looking straight at the camera reads
    about 0. The nose sits 30 mm in front of eyes 64 mm apart, so its sideways offset gives the turn.
    """
    if face.bbox[2] < MIN_FACE_PX:
        return None
    ax, ay = face.left_eye[0] - face.right_eye[0], face.left_eye[1] - face.right_eye[1]
    span = math.hypot(ax, ay)
    if span < 1.0:
        return None
    mid_x, mid_y = (face.left_eye[0] + face.right_eye[0]) / 2, (face.left_eye[1] + face.right_eye[1]) / 2
    off = ((face.nose[0] - mid_x) * ax + (face.nose[1] - mid_y) * ay) / (span * span)
    focal = (width / 2.0) / math.tan(math.radians(HFOV_DEG) / 2.0)
    bearing = math.atan((face.bbox[0] + face.bbox[2] / 2.0 - width / 2.0) / focal)
    return math.atan(off * 64.0 / 30.0) + bearing, bearing


def shrink(frame):
    """The picture cut down by whole steps to at most READ_WIDTH across: a view, nothing is copied."""
    step = max(1, -(-frame.shape[1] // READ_WIDTH))
    return frame if step == 1 else frame[::step, ::step]


class FaceReads:
    """Read the faces in the camera picture beside the motion loop, which only ever picks up the newest read.

    The read used to run inside the motion loop on the full picture: 0.59 s each, four times a second, so the loop turned
    about once a second. Every move waited on it, a glance set off a second after it was decided and turned back as it
    arrived, and the rest of the robot was starved of the processor (look to wake read a picture in 150 ms, not 20).
    """

    def __init__(self, grab, detect, every_s=EVERY_S):
        self.grab, self.detect, self.every_s = grab, detect, every_s
        self.lock = threading.Lock()
        self.wanted_at = -math.inf
        self.latest = None          # (when, faces, width), taken once

    def want(self, now):
        """The motion loop would use a read now. Costs nothing; the reading itself happens in run()."""
        self.wanted_at = now

    def take(self, now):
        """(faces, width) of the newest read, once, or None when there is none or it is old."""
        with self.lock:
            latest, self.latest = self.latest, None
        if latest is None or now - latest[0] > READ_FRESH_S:
            return None
        return latest[1], latest[2]

    def read_once(self, now=None):
        """One read if the loop asked lately. True when a picture was read."""
        now = time.monotonic() if now is None else now
        if now - self.wanted_at > WANT_S:
            return False
        frame = self.grab()
        if frame is None:
            return False
        small = shrink(frame)
        del frame
        faces = self.detect(small)
        with self.lock:
            self.latest = (now, faces, small.shape[1])
        return True

    def run(self, stopping):
        """Read until stopping, at most one picture every every_s. A failed read is skipped, never raised."""
        wait, said = self.every_s, set()
        while not stopping.wait(wait):
            began = time.monotonic()
            try:
                self.read_once(began)
            except Exception as exc:
                if type(exc).__name__ not in said:      # said once per kind of failure, not four times a second
                    said.add(type(exc).__name__)
                    print(f"shared look: could not read a picture ({type(exc).__name__}); it tries again by itself, "
                          f"restart the agent if glances stay away", file=sys.stderr, flush=True)
            wait = max(0.02, self.every_s - (time.monotonic() - began))


# The shared policy's own pacing turns about two seconds after the person does; on the robot the
# glance should read as a quick, natural follow, so the hold and pause are shorter and most holds count.
QUICK_PACING = {"HOLD_MIN_S": 0.3, "HOLD_MAX_S": 0.5, "DELAY_MIN_S": 0.1, "DELAY_MAX_S": 0.25,
                "QUALIFY_SHARE": 0.9, "QUALIFY_SHARE_COMPANY": 1.0}


class SharedLookRunner:
    """Feed the shared policy and glance when it says so. post(yaw_deg) sends the picture once the head is there."""

    def __init__(self, cues, policy=None):
        if policy is None:
            from maipai_bot_host.presence import shared_look
            for name, value in QUICK_PACING.items():
                setattr(shared_look, name, value)
            policy = shared_look.SharedLook()
        self.cues, self.policy = cues, policy
        self.next_at = -math.inf

    def due(self, now):
        """Whether it is time to look at the picture again."""
        return now >= self.next_at

    def step(self, now, faces, width, aim, *, free=True):
        """One read. Returns the head yaw (degrees, positive left) it started a glance to, or None."""
        if not self.due(now):
            return None
        self.next_at = now + EVERY_S
        sample, company = None, 0
        if free and faces:
            attended = max(faces, key=lambda f: f.bbox[2] * f.bbox[3])
            sample = head_turn(attended, width)
            if sample is not None:
                for other in faces:
                    turn = None if other is attended else head_turn(other, width)
                    if turn is not None and abs(turn[1] - sample[1]) <= math.radians(SAME_WAY_DEG):
                        company += 1
        found = self.policy.step(now, sample, not free, company)
        if found is None:
            return None
        # Their nose toward the right of the picture is the robot's right, which is negative yaw.
        side = -1.0 if sample[0] > 0 else 1.0
        yaw = max(-MAX_YAW_DEG, min(MAX_YAW_DEG, aim[0] + side * GLANCE_DEG))
        if self.cues.start("notice", yaw, aim, now) is not None:
            return None
        return yaw
