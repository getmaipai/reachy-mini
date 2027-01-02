"""Stock Reachy body behavior for a live Home session. Run with the daemon's Python."""
import os
os.environ["ORT_DISABLE_TELEMETRY"] = "1"   # onnxruntime phones home to Microsoft unless this is set before it is imported; the kit sends nothing out
import collections
import json
import math
import time
import numpy as np
import importlib
import queue
import random
import signal
import sys
import threading
import urllib.error
import urllib.request

import daemon_link
import home_pair
import home_ports
import body_show
import home_gestures
import home_hold
import idle_rhythm
import head_control
import gaze as gaze_mod
from maipai_bot_host.presence import idle_gaze
from maipai_bot_host.presence.approach import ApproachDetector
from maipai_bot_host.presence.enter_leave import EnterLeave
from maipai_bot_host.presence.antenna_signs import REST as SIGN_REST, AntennaSigns
import posture
from maipai_bot_host.aim import AimLimits, Pose, parse_aim, picture_query
import humane_move
from maipai_bot_host.envvars import env_flag, env_value
import motion_gate
import speaker
from maipai_bot_host import mind_tap
from motion_gate import YAW_LIMIT_DEG, MOVE_SETTLE_S   # the limits live in motion_gate.py, the one gate


def open_robot(factory):
    """The robot with media, or the same robot without it when media cannot come up."""
    try:
        return factory(media_backend="default")
    except Exception as exc:
        print(f"robot started without media ({type(exc).__name__}); the scene upload stays off", file=sys.stderr, flush=True)
        return factory(media_backend="no_media")


DAEMON_API = daemon_link.url()
LOOP_S = 0.02                     # the motion loop wakes this often and drains everything waiting
COMMANDS = ("hearing", "listen_on", "listen_off", "listening", "thinking", "speak", "stop", "quit", "look_up", "scan", "ponder")
MOVE_COMMANDS = ("turn_by", "look_by", "face_front", "hold_still", "aim")      # Home's spoken commands, passed with their numbers
HEAD_ABOVE_TOP = 0.02              # a person box starting this close to the top edge is cut off: the head is above the picture
LOOK_UP_GAP_S = 20.0              # at most one look_up command per this many seconds
LOOK_UP_RETURN_S = 4.0            # a look up that has found nobody for this long comes back to the level resting gaze
LOOK_UP_MAX_RUN = 3               # ... and at most this many in a row until a face is seen or person goes false
THINK_AWAY_DEG = float(os.environ.get("AGENT_THINK_AWAY_DEG", "8") or 0)    # the glance aside while Home thinks; 0 turns it off
THINK_AWAY_AFTER_S = 0.8            # ... this long after Home starts thinking, once any turn has ended
TURN_GAP_S = 1.5                  # at least this long between two turns toward a speaker
TURN_MIN_DEG = 3.0                # ignore a turn smaller than this; small moves only add noise
# The daemon finds faces; we do the steering. Its own steering returns to straight ahead after losing a face and
# overrides every move, so it runs at a weight too small to move anything.
DETECT_WEIGHT = 0.01
FACE_POLL_S = 0.04               # under the finder's 0.1 s between readings (measured 2026-12-20)
FRAME_AGE_S = 0.2                # from the camera seeing a face to its reading's time: detector 41 ms, camera, Pollen's own smoothing
LEAD_S = 0.2                     # aim where a moving face will be this much later ...
LEAD_MAX_DEG = 6.0               # ... but never further ahead than this
LEAD_GAP_S = 0.4                 # readings further apart than this say nothing about speed
FACE_GAIN_DEG = 17.0             # degrees of yaw for a face at the edge of the picture; the loop closes the rest
FACE_PITCH_DEG = 16.0            # measured: 18 to 20 degrees per unit of picture; this lands most of it in one step
NOSE_Y = 0.12                    # the detector reports the nose; holding it a little low in the picture puts the eyes in the middle
SEARCH_GAP_S = 30.0              # she looks for a speaker at most once per this long
NO_FACE_SCAN_S = 2.0             # ... and only when no face has been in view for this long
SOUND_OVER_SEEK_S = 2.0          # a sound cue this soon after a search began replaces it
LOOK_CONFIRM_S = 1.0             # no face for this long after being spoken to before she looks away
LOOK_DEG_PER_S = 70.0            # non-search gaze steering
# Pitch is positive nose down, so looking up is negative. A seated adult's eyes (about 1.2 m) are 7 to 14 degrees above a camera
# about 0.95 m up at 1 to 2 m, so scans, voice turns and the home pose look 8 degrees up (the head also sags about 9 degrees
# below what is asked, which the face steering already allows for).
HOME_PITCH_DEG = -4.0
SCAN_DEG_PER_S = min(25.0, motion_gate.CEILING_DEG_PER_S)  # every search segment stays inside the governor's speed ceiling
SWEEP_SEGMENT_DEG = 45.0         # one eased move per segment, head and body together
SWEEP_WIDE_DEG = 90.0            # a scan goes no wider than this unless a confirmed voice direction points further
FREE_MOVE_MAX_DEG = 60.0         # every head move goes at most this far from where the head is now
FREE_MOVE_DEG_PER_S = 75.0       # ... and at most this fast on average; humane_move keeps the peak under the 120 a second ceiling
FRONT_LIMIT_DEG = 90.0           # no source other than a voice takes the head past this far from straight ahead
VOICE_SOURCES = ("voice", "spoken", "aim")    # sources whose name starts with one of these may go past FRONT_LIMIT_DEG
RECENTER_DEG_PER_S = 20.0
BIG_TURN_DEG = 45.0              # a turn bigger than this is one slow move, not retargeted while it runs
SWEEP_MAX_S = 10.0                # every scan, wake or voice, ends by this long after it starts, then goes back to the front
SWEEP_DWELL_S = 0.4              # look at the picture this long at each stop (a look for a speaker lingers unevenly, from this up)
LOOK_STOPS_DEG = ((18, 30), (62, 72), (110, 122), (148, 165))    # toward the voice side: a glance, wider, over the shoulder, behind
SWEEP_LIMIT_DEG = SWEEP_WIDE_DEG
CANT_SEE_GAP_S = 60.0            # the "I can't see you" line at most this often
CANT_SEE_CLIP = "line_cant_see_1.wav"
RECENTER_IDLE_S = 20.0           # no face and no word for this long: face the front again, once
NEUTRAL_DEG = 3.0                # closer than this to straight ahead counts as neutral
FACE_DEADBAND_X = 0.15           # a face this near the middle is being looked at
FACE_DEADBAND_Y = 0.10
FACE_START_X, FACE_START_Y = 0.38, 0.26    # further off than this starts a correction
FACE_STEADY = 0.3                # two looks in a row must agree this closely, or it is a flicker
BODY_LEAD_SHARE = 0.4            # how far the body has come when the head arrives
FIRST_FRAME_S = 1.0              # the first picture after waking goes up this soon, not after a whole period
NECK_MAX_DEG = 50.0              # never more twist than this while the body is still on its way
CAMERA_WARM_S = 4.0                # a camera just taken back gives black pictures for a moment
DARK_MEAN = 45                     # measured: black wake-up pictures 33, the same room lit about 95
TURN_PICTURE_DEG = 12.0           # a turn this big changes what is in view: take another picture when the head arrives
LOOK_NOW_GAP_S = 5.0              # at most one look_now frame per this many seconds


def acquire_media(opener=urllib.request.urlopen):
    """Hand the media devices back to the robot, which the daemon let go while Home slept."""
    try:
        request = urllib.request.Request(DAEMON_API + "/api/media/acquire", data=b"{}", method="POST",
                                         headers={"Content-Type": "application/json"})
        with opener(request, timeout=8) as response:
            response.read()
        return True
    except Exception as exc:
        print(f"could not acquire media ({type(exc).__name__}); the camera may stay dark", file=sys.stderr, flush=True)
        return False


def apply_state(manager, command):
    """Put the stock movement engine into the state Home just reported."""
    if manager is None:
        return
    if command == "speak":
        manager.set_speaking(True)
        manager.set_listening(False)
    elif command in ("listening", "stop"):
        manager.set_speaking(False)
        manager.set_listening(False)
    elif command == "thinking":
        manager.set_listening(True)      # antennas hold still while the brain works, as the stock app does
        manager.set_speaking(False)


class Reading(tuple):
    """(x, y) of a face, plus ts: when the daemon's finder made it, on time.monotonic()'s clock. None when it did not say."""
    ts = None


def face_poll_s():
    """How long between face reads: FACE_POLL_S, or one per finder reading (10 a second) once the computer is warm."""
    import thermal_shed
    return 0.1 if thermal_shed.SHED.vision_hz < 5.0 else FACE_POLL_S


def warm_block(name, blocked):
    """`blocked`, or "too warm" for a gesture while the thermal ladder has gestures off (75 C)."""
    if blocked is None and name in GESTURE_CUES + ("go_on", "mood", "gesture", "frames", "dance"):
        import thermal_shed
        if thermal_shed.SHED.gestures_suspended:
            return "too warm"
    return blocked


class ReadPacer:
    """Paces camera reads by the shared thermal ladder: at most vision_hz reads a second once the computer is warm."""

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.last_at = None

    def due(self):
        import thermal_shed
        hz = thermal_shed.SHED.vision_hz
        return hz >= 5.0 or self.last_at is None or self.clock() - self.last_at >= 1.0 / hz

    def paced(self, read):
        """A read function that gives None until the next read is due, so a fast loop still reads at the shared rate."""
        def paced_read():
            if not self.due():
                return None
            value = read()
            self.last_at = self.clock()
            return value
        return paced_read


class SmileReader:
    """The smile read beside the motion loop, never in it: one read in flight at a time, and paced by the shared
    vision rate once the computer is warm (two reads a second from 70 C)."""

    def __init__(self, get_frame, crop_of, observe, *, clock=time.monotonic):
        self._get_frame, self._crop_of, self._observe, self._clock = get_frame, crop_of, observe, clock
        self._lock = threading.Lock()
        self._in_flight = False
        self._last_at = None

    def gap_s(self):
        """Seconds between reads: the face poll's own pace while cool, the shared vision rate once warm."""
        import thermal_shed
        hz = thermal_shed.SHED.vision_hz
        return 1.0 / hz if hz < 5.0 else FACE_POLL_S

    def request(self):
        """Ask for one read when one is due and none is in flight. Never waits: the motion loop keeps moving."""
        now = self._clock()
        if self._last_at is not None and now - self._last_at < self.gap_s():
            return False
        with self._lock:
            if self._in_flight:
                return False
            self._in_flight = True
        self._last_at = now
        threading.Thread(target=self._read, daemon=True).start()
        return True

    def _read(self):
        try:
            frame = self._get_frame()
            self._observe(self._crop_of(frame) if frame is not None else None)
        except Exception as exc:
            print(f"smile read failed: {type(exc).__name__}; the next read tries again", file=sys.stderr, flush=True)
        finally:
            with self._lock:
                self._in_flight = False


APPROACH_READ_S = 1.0      # robot setting AGENT_APPROACH: one face read this often, never faster
ENTER_WIDTH, LEAVE_WIDTH = 0.12, 0.07   # face width as a share of the picture: in at the first, out under the second (unmeasured)


def face_width(detector, frame):
    """The widest face in the picture as a share of its width, or None."""
    return max((face.bbox[2] / frame.shape[1] for face in detector.detect(frame)), default=None)


def approach_watch(read_width, stopping):
    """Somebody walking up (commons presence/approach): the antennas perk, nothing else moves and nothing is said.

    Reads stop while the computer is warm. A picture that cannot be read is skipped."""
    import thermal_shed
    detector = ApproachDetector()
    # One over the width stands in for distance: a face half as wide is about twice as far.
    visit = EnterLeave(near_m=1.0 / ENTER_WIDTH, far_m=1.0 / LEAVE_WIDTH)
    while not stopping.wait(APPROACH_READ_S):
        try:
            if thermal_shed.SHED.vision_hz < 5.0:
                continue
            width, now = read_width(), time.monotonic()
            for edge in visit.update(now, 1.0 / width if width else None):
                print(f"{time.strftime('%H:%M:%S')} approach: somebody {'came close' if edge == 'enter' else 'left'}", file=sys.stderr, flush=True)
                if edge == "leave":
                    detector.reset()    # the next person needs their own growth
            if detector.update(now, width):
                print(f"{time.strftime('%H:%M:%S')} approach: somebody is walking up", file=sys.stderr, flush=True)
                perk_antennas()
        except Exception as exc:
            print(f"approach read failed: {type(exc).__name__}", file=sys.stderr, flush=True)


def face_target(get=None):
    """(x, y) of the face the daemon sees, each -1 to 1 across the picture, or None."""
    try:
        face = daemon_link.read_face(get)
        if face["detected"] is not True:
            return None
        found = Reading((float(face["x"]), float(face["y"])))
        found.ts = face.get("ts")
        mind_tap.event("sense", "face", lambda: f"face position x={found[0]:.2f} y={found[1]:.2f}")
        return found
    except Exception:
        return None


class FaceSteer:
    """Turns looks at a face into corrections, only when two in a row agree.

    It starts only when the face is well off the middle and then finishes the job. Without that, the idle movement
    itself (and a person's small movements) set off a correction every second, which looked like twitching.
    """

    def __init__(self, chasing=False):
        self.last = None
        self.chasing = chasing          # True right after a turn or a look-around: settle precisely once

    def moved(self):
        self.last = None                # pictures from before the move say nothing now

    def update(self, face):
        """(yaw change, pitch change) in degrees to bring the face to the middle, or None to stay."""
        ts = getattr(face, "ts", None)
        if ts is not None and ts == getattr(self.last, "ts", None):
            return None                     # the same frame polled again says nothing new
        last, self.last = self.last, face
        if face is None or last is None or abs(face[0] - last[0]) > FACE_STEADY:
            return None
        x, y = face
        high = y - NOSE_Y
        if not self.chasing and abs(x) <= FACE_START_X and abs(high) <= FACE_START_Y:
            return None
        yaw = -x * FACE_GAIN_DEG if abs(x) > FACE_DEADBAND_X else 0.0
        pitch = high * FACE_PITCH_DEG if abs(high) > FACE_DEADBAND_Y else 0.0
        self.chasing = bool(yaw or pitch)
        return (yaw, pitch) if self.chasing else None


def scan_enabled():
    """The robot.scan setting (AGENT_SCAN), on unless switched off: she looks for someone who spoke to her."""
    return env_flag("AGENT_SCAN", True)


def make_wake_scan(detector):
    """The look round on waking stays something a person asks for: only AGENT_SCAN set to on, never the default."""
    asked = env_flag("AGENT_SCAN")
    return WakeScan() if (detector is not None and asked) else None


def step_seconds(a, b):
    """How long one scan segment takes: the scan speed, or slower if the gate's limits say so."""
    return motion_gate.plan_duration(a, b, max(0.4, abs(b - a) / SCAN_DEG_PER_S))


def capped_move(now_yaw, now_pitch, yaw, pitch, duration):
    """(yaw, pitch, seconds) of a free move: no further than FREE_MOVE_MAX_DEG and no faster than FREE_MOVE_DEG_PER_S."""
    change = yaw - now_yaw
    if abs(change) > FREE_MOVE_MAX_DEG:
        yaw = now_yaw + math.copysign(FREE_MOVE_MAX_DEG, change)
    seconds = max(duration, abs(yaw - now_yaw) / FREE_MOVE_DEG_PER_S, abs(pitch - now_pitch) / FREE_MOVE_DEG_PER_S)
    return yaw, pitch, seconds


def plan_move(now_yaw, now_pitch, yaw, pitch, duration, source):
    """(yaw, pitch, seconds) for one head move from (now_yaw, now_pitch), whatever asked for it.

    Every source gets the same cap: FREE_MOVE_MAX_DEG away and no faster than FREE_MOVE_DEG_PER_S. Only a voice keeps the
    head past FRONT_LIMIT_DEG; anything else stops at the wider of FRONT_LIMIT_DEG and where a voice already left it."""
    yaw, pitch = motion_gate.clamp(yaw, pitch)
    if not str(source).startswith(VOICE_SOURCES) and abs(yaw) > FRONT_LIMIT_DEG and abs(yaw) > abs(now_yaw):
        yaw = math.copysign(max(FRONT_LIMIT_DEG, abs(now_yaw)), yaw)
    yaw, pitch, seconds = capped_move(now_yaw, now_pitch, yaw, pitch, duration)
    seconds = max(motion_gate.plan_duration(now_yaw, yaw, seconds), motion_gate.plan_duration(now_pitch, pitch, seconds))
    return yaw, pitch, seconds


def move_log(source, now_yaw, yaw, pitch, seconds, now_pitch=None):
    """One line for home.log: who moved the head, from where to where, and for how long."""
    tilt = f"{pitch:.1f}" if now_pitch is None else f"{now_pitch:.1f} -> {pitch:.1f}"
    mind_tap.event("do", "head_move", lambda: f"target yaw {yaw:.1f}, pitch {pitch:.1f}; source {source}")
    return f"move: {source} head {now_yaw:.1f} -> {yaw:.1f} deg, pitch {tilt}, {seconds:.1f} s"


class OutsideMove:
    """Another program is moving the head (a look-around run by hand, Pollen's app): follow it, never fight it."""

    def __init__(self):
        self.active = False
        self.last = None

    def update(self, now, actual_yaw, aim_yaw, own_until):
        """True when the kit should take the present pose as its aim now."""
        if now < own_until or abs(actual_yaw - aim_yaw) <= OUTSIDE_DEG:
            self.active = False
            return False
        self.active = True
        if self.last is not None and now - self.last < OUTSIDE_FOLLOW_S:
            return False
        self.last = now
        return True


OUTSIDE_DEG = 20.0        # the head is this far from where the kit last sent it, with no move of its own under way
OUTSIDE_FOLLOW_S = 0.3    # follow another program's move this often, so nothing snaps back when it lets go


def recenter_seconds(distance_deg):
    return max(1.5, abs(distance_deg) / RECENTER_DEG_PER_S)


def turn_under_way(change, now, busy_until, clear):
    """A big turn is one slow move: a new turn_to is ignored until it is done, unless a clear speaker asks."""
    return bool(not clear and abs(change) > BIG_TURN_DEG and now < busy_until)


LOOK_HOLD_S = 10.0               # a spoken look is held about this long, then the head goes back
HOLD_STILL_MAX_S = 120.0
LOOK_MAX_YAW_DEG, LOOK_MAX_PITCH_DEG = 60.0, 30.0       # a look is small


class CommandPlan:
    """Moves Home asked for by voice: turn around, look somewhere, face front, hold still. Each is a few slow capped segments.

    next(now) gives the next (yaw, pitch, seconds) or None; the loop makes it with move_head, which caps it again."""

    def __init__(self):
        self.steps = []
        self.back = None            # (yaw, pitch, seconds) a look returns to
        self.back_at = None
        self.still_until = 0.0
        self.aim_pending = self.aim_hold_active = False     # a hold asked for by an aim: on its way there, then counting
        self.aim_hold_s = 0.0

    def _speed(self, max_dps):
        try:
            return max(5.0, min(FREE_MOVE_DEG_PER_S, float(max_dps)))
        except (TypeError, ValueError):
            return FREE_MOVE_DEG_PER_S

    def _segments(self, start, end, speed):
        """Steps from start (yaw, pitch) to end in pieces of at most FREE_MOVE_MAX_DEG, each at the given speed."""
        count = max(1, math.ceil(abs(end[0] - start[0]) / FREE_MOVE_MAX_DEG - 1e-9))
        steps, last = [], start
        for i in range(1, count + 1):
            point = (start[0] + (end[0] - start[0]) * i / count, start[1] + (end[1] - start[1]) * i / count)
            if i == count:
                point = end
            seconds = max(abs(point[0] - last[0]), abs(point[1] - last[1])) / speed
            steps.append((point[0], point[1], max(0.6, seconds)))
            last = point
        return steps

    def _release(self):
        self.still_until = 0.0
        self.steps, self.back, self.back_at = [], None, None
        self.aim_pending = self.aim_hold_active = False

    def turn_by(self, current_yaw, yaw_deg, max_dps, now):
        self._release()
        want = current_yaw + yaw_deg
        if abs(want) > YAW_LIMIT_DEG and abs(current_yaw - yaw_deg) <= YAW_LIMIT_DEG:
            want = current_yaw - yaw_deg               # the other way round stays inside the limits
        want = max(-YAW_LIMIT_DEG, min(YAW_LIMIT_DEG, want))
        self.steps = self._segments((current_yaw, HOME_PITCH_DEG), (want, HOME_PITCH_DEG), self._speed(max_dps))

    def look_by(self, current, yaw_deg, pitch_deg, max_dps, now):
        self._release()
        speed = self._speed(max_dps)
        dy = max(-LOOK_MAX_YAW_DEG, min(LOOK_MAX_YAW_DEG, yaw_deg))
        dp = max(-LOOK_MAX_PITCH_DEG, min(LOOK_MAX_PITCH_DEG, pitch_deg))
        end = (max(-YAW_LIMIT_DEG, min(YAW_LIMIT_DEG, current[0] + dy)),
               max(motion_gate.PITCH_MIN_DEG, min(motion_gate.PITCH_MAX_DEG, current[1] + dp)))
        self.steps = self._segments(current, end, speed)
        self.back = self._segments(end, current, speed)[-1]
        self.back_at = now + LOOK_HOLD_S

    def face_front(self, current, max_dps, now):
        self._release()
        self.steps = self._segments(current, (0.0, HOME_PITCH_DEG), self._speed(max_dps))

    def aim(self, current, yaw_deg, pitch_deg, max_dps, hold_s, now):
        """Replace all earlier movement with one absolute, non-returning pose."""
        self._release()
        self.aim_pending = self.aim_hold_active = hold_s > 0
        speed = self._speed(max_dps)
        end = (current[0] if yaw_deg is None else yaw_deg,
               current[1] if pitch_deg is None else pitch_deg)
        self.steps = self._segments(current, end, speed)
        self.aim_hold_s = max(0.0, min(1800.0, hold_s))
        self.still_until = 0.0

    def arrived(self, now):
        """The head is where the last aim asked: its hold starts counting."""
        self.aim_pending = False
        self.still_until = now + self.aim_hold_s

    def aim_held(self, now):
        """True from an aim with a hold until that hold ends, the way there included. Only Home ends it sooner."""
        return self.aim_pending or (self.aim_hold_active and self.holding(now))

    def hold_still(self, now, seconds):
        self.steps, self.back, self.back_at = [], None, None
        self.aim_pending = self.aim_hold_active = False
        try:
            seconds = max(0.0, min(HOLD_STILL_MAX_S, float(seconds)))
        except (TypeError, ValueError):
            seconds = 30.0
        self.still_until = now + seconds

    def holding(self, now):
        return now < self.still_until

    def busy(self):
        return bool(self.steps or self.back)

    def next(self, now):
        if self.holding(now):
            return None
        if self.steps:
            return self.steps.pop(0)
        if self.back is not None and now >= self.back_at:
            step, self.back = self.back, None
            return step
        return None


def arc_stops(side, limit=None):
    """The stops of one whole arc: out to the limit on `side`, back through the middle, out to the limit on the other side."""
    limit = max(SWEEP_LIMIT_DEG, min(YAW_LIMIT_DEG, abs(limit or 0.0)))     # 90, or as far as a confirmed voice points
    magnitudes = [SWEEP_SEGMENT_DEG * n for n in range(1, int(limit // SWEEP_SEGMENT_DEG) + 1)]
    if magnitudes[-1] < limit:
        magnitudes.append(limit)                            # 45, 90 (or on to the voice): segments of 45 degrees or less
    return [side * v for v in magnitudes] + [side * v for v in magnitudes[-2::-1]] + [0.0] + [-side * v for v in magnitudes]


def scan_log(kind, yaw, pitch, faces):
    """One log line per scan stop: where the camera looked, at what pitch, and how many faces its detector found."""
    return f"scan: {kind} stop yaw={yaw:.0f} pitch={pitch:.0f} faces={faces}"


def say_cant_see_enabled():
    """The robot.say_cant_see setting (AGENT_SAY_CANT_SEE), off unless set: the robot never speaks about not seeing you."""
    return env_flag("AGENT_SAY_CANT_SEE")


def steps_toward(start, end):
    """The yaws from start to end in moves no longer than one free move, ending exactly on end."""
    moves = max(1, math.ceil(abs(end - start) / FREE_MOVE_MAX_DEG))
    return [round(start + (end - start) * n / moves, 1) for n in range(1, moves)] + [end]


def scan_move_duration(start, end):
    """Duration for one search move, with its requested speed bounded by the motion governor."""
    return max(0.4, abs(end - start) / SCAN_DEG_PER_S)


class Search:
    """Spoken to and no face in view: look for them the way a person would, once per SEARCH_GAP_S.

    A glance toward the voice's side, then wider, then over that shoulder and behind (the microphones can hear behind as front).
    No two looks are the same. The next face poll ends it the moment a face is seen (next() drops what is left)."""

    def __init__(self, rng=random):
        self.rng = rng
        self.steps = []
        self.at = 0.0               # the yaw of the last step handed out
        self.last = None
        self.running = False        # kept for the loop's check; a search is just its steps
        self.explicit = False       # only a search explicitly requested with seek survives a sound cue
        self.started = None         # when the search in progress began (SWEEP_MAX_S counts from here)
        self.homing = False         # the way back to rest has begun
        self.finished = False       # a whole search ended with no face
        self.end = 0.0              # where the head comes to rest when nobody is found
        self.said = None            # when the "I can't see you" line was last said

    def start(self, yaw, now, voice_yaw=None, explicit=False):
        if self.steps or (not explicit and self.last is not None and now - self.last < SEARCH_GAP_S):
            return False
        self.last = now
        self.started, self.homing, self.at = now, False, yaw
        self.explicit = bool(explicit)
        heard = voice_yaw if voice_yaw is not None and abs(voice_yaw) >= TURN_MIN_DEG else yaw
        base = yaw if voice_yaw is None else round(motion_gate.clamp(voice_yaw, 0.0)[0], 1)
        side = -1.0 if heard < -TURN_MIN_DEG else 1.0 if heard > TURN_MIN_DEG else self.rng.choice((-1.0, 1.0))
        self.end = 0.0 if voice_yaw is None else base    # nobody found: turn back to the voice, not to the front
        stops = [] if voice_yaw is None or abs(base - yaw) <= TURN_MIN_DEG else [base]     # look at the voice first
        for low, high in LOOK_STOPS_DEG:
            stop = round(motion_gate.clamp(base + side * self.rng.uniform(low, high), 0.0)[0], 1)
            if not stops or abs(stop - stops[-1]) > TURN_MIN_DEG:
                stops.append(stop)
        steps = [(stop, round(SCAN_PITCH_DEG + self.rng.uniform(-4.0, 3.0), 1)) for stop in stops]
        self.steps = steps + [(back, HOME_PITCH_DEG) for back in steps_toward(stops[-1], self.end)]     # then back to rest
        return True

    def drop(self):
        """A voice said where to look: whatever was left of the search is gone."""
        self.steps = []
        self.running = False

    def dwell(self):
        """How long to look at this stop: uneven, as a person does."""
        return SWEEP_DWELL_S + self.rng.uniform(0.0, 0.5)

    def expired(self, now):
        """True when the search has used its SWEEP_MAX_S and has not yet started home: stop at once."""
        return bool(self.steps and not self.homing and self.started is not None and now - self.started >= SWEEP_MAX_S)

    def begin(self, yaw, now, face, why, face_seen_at=None, scan_on=True, voice_yaw=None, explicit=False):
        """Start the one search unless a face is in view or was seen just now, or one ran lately; the log line, or None."""
        if not scan_on or face is not None or (face_seen_at is not None and now - face_seen_at < NO_FACE_SCAN_S) or not self.start(yaw, now, voice_yaw, explicit):
            return None
        return f"turn: scanning, no face, {why}"

    def next(self, face, now=None):
        """The next (yaw, pitch) to try, or None when there is a face or nowhere left.

        Past SWEEP_MAX_S (when now is given) everything left is dropped for the way back to rest, and the next
        search waits SEARCH_GAP_S from here."""
        if face is not None:
            self.steps = []
            self.running = False
        elif now is not None and self.expired(now):
            self.steps = [(back, HOME_PITCH_DEG) for back in steps_toward(self.at, self.end)]
            self.homing = True
            self.last = now
        if self.steps:
            step = self.steps.pop(0)
            self.at = step[0]
            self.finished = not self.steps          # every look was taken and nobody came into view
            return step
        return None

    def take_finished(self, now):
        """True once when a full sweep found nobody, and at most once per CANT_SEE_GAP_S: time to say so."""
        if not self.finished:
            return False
        self.finished = False
        if self.said is not None and now - self.said < CANT_SEE_GAP_S:
            return False
        self.said = now
        return True


class Recenter:
    """Face the front again, once, when nobody has been seen or heard for RECENTER_IDLE_S."""

    def __init__(self, start=0.0):
        self.quiet_from = start     # the last face seen or word heard
        self.done = False           # recentered during this quiet spell

    def activity(self, now):
        self.quiet_from, self.done = now, False

    def update(self, now, face, aim, busy):
        """(yaw, pitch) to return to, or None."""
        if face is not None:
            self.activity(now)
            return None
        if busy or self.done or now - self.quiet_from < RECENTER_IDLE_S:
            return None
        if abs(aim[0]) <= NEUTRAL_DEG and abs(aim[1] - HOME_PITCH_DEG) <= NEUTRAL_DEG:
            return None
        self.done = abs(aim[0]) <= FREE_MOVE_MAX_DEG      # a far head comes home 60 degrees at a time, each a slow move
        return (0.0, HOME_PITCH_DEG)


SCAN_AFTER_WAKE_S = 0.5          # starting this helper takes seconds, so the head lift is over by then
SCAN_PITCH_DEG = HOME_PITCH_DEG  # the robot sits below people
SCAN_DWELL_S = 0.3               # let the picture go still before looking at it
HALF_WIDTH_DEG, HALF_HEIGHT_DEG = 45.0, 30.0


class WakeScan:
    """Look around once after waking and settle on the closest person: the biggest face."""

    def __init__(self, started=None):
        self.stops = [0.0] + arc_stops(1.0)    # straight ahead first, then the whole arc once, as the voice search does
        self.started = started       # when the scan began; SWEEP_MAX_S counts from here
        self.best = None             # (size, yaw, pitch)
        self.looking = False         # at a stop, waiting to look at the picture

    def add(self, faces, yaw, pitch):
        """faces are (size, x, y), x and y -1 to 1 across the picture, seen while facing yaw and pitch."""
        for size, x, y in faces:
            if self.best is None or size > self.best[0]:
                self.best = (size, yaw - x * HALF_WIDTH_DEG, pitch + (y - NOSE_Y) * HALF_HEIGHT_DEG)
        if self.best is not None:
            self.stops = []          # found someone: stop here and lock on; looking further only turns away from them

    def expired(self, now):
        return bool(self.stops and self.started is not None and now - self.started >= SWEEP_MAX_S)

    def next_stop(self, now=None):
        if now is not None:
            if self.started is None:
                self.started = now
            elif self.expired(now):
                self.stops = []      # out of time: back to the front
        return self.stops.pop(0) if self.stops else None

    def target(self):
        """(yaw, pitch) to settle on: the face found, or the default front and level when nobody was found."""
        return (self.best[1], self.best[2]) if self.best else (0.0, HOME_PITCH_DEG)


def faces_in(detector, frame):
    """(size, x, y) for each face in a camera picture."""
    height, width = frame.shape[:2]
    return [(face.bbox[2] * face.bbox[3] / (width * height), face.nose[0] / (width - 1) * 2 - 1, face.nose[1] / (height - 1) * 2 - 1)
            for face in detector.detect(frame)]


def largest_face_crop(detector, frame):
    """Return a temporary crop of the largest detected face, or None."""
    faces = detector.detect(frame)
    if not faces:
        return None
    face = max(faces, key=lambda item: item.bbox[2] * item.bbox[3])
    x, y, width, height = (int(v) for v in face.bbox)
    h, w = frame.shape[:2]
    x, y = max(0, x), max(0, y)
    return frame[y:min(h, y + max(0, height)), x:min(w, x + max(0, width))].copy()


def cap_set_target(robot, clock=time.monotonic, stopped=None, governed=None):
    """Hold every target of this helper while a hand is on the robot. It is the one call the movement manager sends through.

    Speed is not limited here any more (2026-12-19). The one speed limit is the governor inside the daemon
    (governed_daemon.py), which every program's motor write passes, and the helper's moves are planned to peak under it
    (humane_move.py). This used to be a second limiter, ramping each target from the measured pose 60 times a second: two
    limiters in a row, one of them fed by a lagging measurement, turned an eased move into a row of small stops.

    While stopped() is true (handling_watch.blocked) the target is the one sent last, so a move in flight stops within one
    tick where it is: it neither finishes nor snaps. The movement manager goes on asking and is not answered."""
    if stopped is None:
        import handling_watch
        stopped = handling_watch.blocked
    if governed is None:
        import motion_gate
        governed = motion_gate.governed
    beat = [float("-inf"), False]        # when the governor was last asked, and what it said (asked at most once a second)

    def held_back():
        if clock() - beat[0] >= 1.0:
            beat[0], beat[1] = clock(), governed()
        return stopped() or not beat[1]

    send = getattr(robot, "set_target", None)
    if send is None:
        return None                     # nothing here sends targets (a stand-in robot in a test)
    held = {}

    def set_target(head=None, antennas=None, body_yaw=None):
        if held_back():
            if not held:
                return None             # nothing sent yet: send nothing rather than a move
            return send(head=None if head is None else held.get("head"), antennas=None if antennas is None else held.get("antennas"),
                        body_yaw=None if body_yaw is None else held.get("body_yaw"))
        for name, value in (("head", head), ("antennas", antennas), ("body_yaw", body_yaw)):
            if value is not None:
                held[name] = value
        return send(head=head, antennas=antennas, body_yaw=body_yaw)

    robot.set_target = set_target
    return held


def hermite(s, m0=0.0):
    """Progress 0..1 at fraction s of a move that starts at m0 times the average speed and ends at rest.
    m0 = 0 is the smoothstep (soft start); up to 1.5 the peak stays at 1.5 times the average, which plan_duration allows for; above that the peak is the start speed itself."""
    s = max(0.0, min(1.0, s))
    return (s ** 3 - 2 * s ** 2 + s) * m0 + (3 * s ** 2 - 2 * s ** 3)


def eased(move_class, m0=0.0):
    """The same move with a soft stop, and a soft start unless the head is already moving the same way (m0 > 0 carries that speed on);
    the stock one runs at a constant speed, which looks mechanical."""
    class Eased(move_class):
        def evaluate(self, t):
            p = max(0.0, min(1.0, t / self.duration))
            return super().evaluate(self.duration * hermite(p, m0))
    return Eased


def glided(move_class):
    """The same move along humane_move.glide: a smooth ramp up, a cruise and a smooth ramp down, for a head-only move (a glance, a tilt)."""
    class Glided(move_class):
        def evaluate(self, t):
            return super().evaluate(self.duration * humane_move.glide(t / self.duration if self.duration > 0 else 1.0))
    return Glided


_under_way = None        # the turn being made: (monotonic start, humane_move.Turn)


def head_speed_now(now):
    """How fast the head is turning in the move under way, degrees a second, signed; 0 when it is at rest."""
    if _under_way is None:
        return 0.0
    started, turn = _under_way
    return turn.head_speed(now - started)


def turning(move_class, create_head_pose, turn, antennas):
    """A queued move that follows a humane_move.Turn: the head leads, the body follows, the antennas trail and settle."""
    rest = np.array(antennas, dtype=float)

    class Turning(move_class):
        _ticked = None

        def evaluate(self, t):
            made = []
            hear = listen_step(0.0 if self._ticked is None else max(0.0, min(0.05, t - self._ticked)))
            self._ticked = t

            def set_pose(head, body, _ease):        # the shared humane_motion seam: where a planned pose reaches the motors
                yaw, pitch, roll = head             # the listening tilt rides along: a turn never drops the pose
                made.append((create_head_pose(0, 0, 0, roll + HEARD_TILT_DEG * hear, pitch, yaw, degrees=True), math.radians(body)))
            pose = turn.at(t)
            humane_move.ReachyHumane(set_pose).goto(pose[:3], pose[3], min(1.0, t / turn.seconds) if turn.seconds > 0 else 1.0)
            head_pose, body_rad = made[0]
            antennas = rest + math.radians(pose[4])
            return (head_pose, antennas + hear * (np.array([HEARD_ANTENNA, -HEARD_ANTENNA]) - antennas), body_rad)

    return Turning


def body_target_deg(yaw):
    """Where the body ends up for a head facing yaw: the same way, but never past its own limit (the head covers the rest)."""
    return max(-motion_gate.BODY_YAW_LIMIT_DEG, min(motion_gate.BODY_YAW_LIMIT_DEG, yaw))


def sweep_seconds(steps, start_yaw):
    """How long a planned sweep takes up to the moment its arc is covered (the way home is not counted):
    each segment at the gate's speed and acceleration limits plus the look at each stop."""
    total, at = 0.0, start_yaw
    for yaw, _pitch in steps[:-1]:
        total += step_seconds(at, yaw) + SWEEP_DWELL_S
        at = yaw
    return total


def say_line(path, spk=None, seconds=None):
    """Play one canned line through the speaker owner at the lowest priority: Home's turn or a help line wins; False when dropped."""
    spk = spk or speaker.DEFAULT
    if seconds is None:
        try:
            import wave
            with wave.open(path) as w:
                seconds = min(15.0, w.getnframes() / float(w.getframerate()) + 0.3)
        except Exception:
            seconds = 3.0

    def go():
        import sound_out
        sound_out.play(path, lambda message: print(f"say_line: {message}", file=sys.stderr, flush=True), seconds)
    try:
        return spk.play(speaker.OTHER, os.path.basename(path), go, ttl=seconds + 6)
    except Exception as exc:
        print(f"say_line: could not play {os.path.basename(path)}: {exc}", file=sys.stderr, flush=True)
        return False


def daemon_post(path, body, timeout=5):
    request = urllib.request.Request(DAEMON_API + path, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
    urllib.request.urlopen(request, timeout=timeout).read()


def body_on_the_way(body_now, yaw):
    """Where the body is when the head has arrived: behind it, but never far enough to wring the neck."""
    mid = body_now + (body_target_deg(yaw) - body_now) * BODY_LEAD_SHARE
    return max(yaw - NECK_MAX_DEG, min(yaw + NECK_MAX_DEG, mid))


_presence_at = time.monotonic()      # the last time a face was in view or Home sent anything: somebody is around


def note_presence():
    global _presence_at
    _presence_at = time.monotonic()


def room_is_empty():
    """True when no face and no word from Home for EMPTY_AFTER_S: no looking about until somebody comes back."""
    return (time.monotonic() - _presence_at) * TIME_SCALE > EMPTY_AFTER_S


IDLE_BURST_S = 6.0          # a little extra life (a slow nod, a tilt, a small look about) lasts this long ...
IDLE_REST_S = (30.0, 70.0)  # ... and comes back after this long, never on a beat
IDLE_FIRST_S = (8.0, 20.0)
EMPTY_AFTER_S = 600.0       # nobody for ten minutes: no more looking about until a face or Home is back (it still breathes)
TIRED_FROM_S, TIRED_FULL_S = 180.0, 480.0     # quiet this long it starts to tire, and by this long it is as tired as it gets
TIRED_DROOP_DEG = 7.0       # a tired head sits this much lower


def tiredness():
    """0 while somebody is around, rising to 1 as the quiet goes on."""
    quiet = (time.monotonic() - _presence_at) * TIME_SCALE
    return max(0.0, min(1.0, (quiet - TIRED_FROM_S) / (TIRED_FULL_S - TIRED_FROM_S)))


def calm_stock_breathing(moves=None):
    """Pollen's idle plays until our first move is queued; give it our antenna sway, not 15 degrees at 0.5 Hz (fidgety, 2026-12-20)."""
    try:
        moves = moves or importlib.import_module("reachy_mini_conversation_app.moves")
        stock = moves.BreathingMove
    except (ImportError, AttributeError):
        return
    if getattr(stock, "_calmed", False):
        return
    first = stock.__init__

    def init(self, *args, **kwargs):
        first(self, *args, **kwargs)
        self.antenna_sway_amplitude = np.deg2rad(humane_move.SWAY_DEG)
        self.antenna_frequency = humane_move.SWAY_HZ

    stock.__init__, stock._calmed = init, True


HEARD_EASE_S = 0.35         # and takes this long to come and go
HEARD_ANTENNA = 0.25        # radians: right antenna here, left at its negative, up and tipped in
HEARD_TILT_DEG = 6.0        # the head tilts to one side, as a person does (owner, 2026-12-20: not back)
LISTEN_QUIET_S = 8.0       # listening and nobody speaks: the pose lets go by itself (owner, 2026-12-21: it got stuck)
LISTEN_HEARD_S = 3.0       # speech still coming in keeps a pose that is already on this much longer
LISTEN_MAX_S = 30.0        # and whatever is heard, one pose never lasts longer than this
_listening = False         # the robot is listening to you (owner, 2026-12-21: the pose means that and nothing else)
_listen_until = -math.inf  # when the pose ends if nothing ends it sooner
_listen_level = 0.0        # 0 at rest, 1 in the pose: one value for every move, so a new move never starts the pose again


def listen_step(dt):
    """Ease the pose toward on or off by dt seconds and return how much of it shows (0 to 1).

    Every move calls this, turns included. Until 2027-01-01 each idle motion kept its own value starting at 0 and a turn had
    none, so each head move dropped the pose; with a move every few seconds the eyes were cyan and the pose was never seen."""
    global _listen_level
    want = 1.0 if listening_pose() else 0.0
    _listen_level += max(-dt / HEARD_EASE_S, min(dt / HEARD_EASE_S, want - _listen_level))
    return humane_move.min_jerk(_listen_level)
_listen_cap = -math.inf


def _pose_log(text):
    print(f"{time.strftime('%H:%M:%S')} pose: {text}", file=sys.stderr, flush=True)


def tell_client(word):
    """One word up the pipe to the voice client: "stare" (a held look) or "pose_off" (the listening pose ended by itself)."""
    fd = os.environ.get("AGENT_STARE_FD")
    if fd:
        try:
            os.write(int(fd), word.encode() + b"\n")
        except (OSError, ValueError):
            pass


FLOOR_GRACE_S = 1.0         # a pose held for Home's floor outlives it by this much, in case the close message is lost


def set_listening_pose(on, why="", hold_s=None):
    """Home is listening (on) or stopped listening (off). On always carries its own end, so no lost message leaves it up.

    hold_s: Home's floor is open for this long, so the pose holds that long and not the 8 s "nobody spoke" (2027-01-02:
    the signs show the floor); Home's close or renewal normally arrives first."""
    global _listening, _listen_until, _listen_cap
    now = time.monotonic()
    was = listening_pose(now)
    _listening = bool(on)
    if on and hold_s:
        _listen_until = _listen_cap = now + min(float(hold_s), LISTEN_MAX_S) + FLOOR_GRACE_S
    elif on:
        _listen_until, _listen_cap = now + LISTEN_QUIET_S, now + LISTEN_MAX_S
    if bool(on) != was:
        _pose_log(f"listening {'on' if on else 'off'}{' (' + why + ')' if why else ''}")


def keep_listening_pose():
    """Speech is still coming in. It never starts the pose; it only keeps one from ending in the middle of a sentence."""
    global _listen_until
    now = time.monotonic()
    if listening_pose(now):
        _listen_until = min(max(_listen_until, now + LISTEN_HEARD_S), _listen_cap)


def listening_pose(now=None):
    """True while the pose should show. It ends itself: nobody spoke, or it has been up for LISTEN_MAX_S."""
    global _listening
    now = time.monotonic() if now is None else now
    if _listening and now >= _listen_until:
        _listening = False
        limit = now >= _listen_cap
        _pose_log(f"listening off ({f'up for {LISTEN_MAX_S:g} s, the limit' if limit else 'nobody spoke'})")
        tell_client("pose_off")     # the eyes leave cyan with the antennas: one sign, one end
    return _listening


PERK_S = 0.9                # a noise perks the antennas up and lets them back, in this long
PERK_ANTENNA = 0.1          # radians: right antenna here, left at its negative, at the top of the perk
_noise_at = -math.inf


def perk_antennas():
    """A noise that is not speech: the antennas answer and nothing else moves."""
    global _noise_at
    _noise_at = time.monotonic()


SIGN_MAX_S = 10.0           # a clip is 8 s at most: a sign whose "over" was lost ends by itself
_sign_pose = np.zeros(2)    # radians, right then left, as the antennas are sent
_sign_until = -math.inf


def _sign_move(left_deg, right_deg):
    global _sign_pose, _sign_until
    if (left_deg, right_deg) == SIGN_REST:
        _sign_until = -math.inf
    else:
        _sign_pose, _sign_until = np.radians([right_deg, left_deg]), time.monotonic() + SIGN_MAX_S


_signs = AntennaSigns(_sign_move)


def show_sign(state):
    """The shared antenna sign for this state (commons presence/antenna_signs); the idle move eases to it and back."""
    _signs.show(None)        # so a sign that ran out by time can be shown again
    _signs.show(state)


SPEECH_HOLD_S = 0.8         # the antennas stay put this long after the last "hearing" (one comes every 0.4 s)
SWAY_CATCH_RAD_S = 0.2      # how fast the sway picks up again afterwards, so it never jumps
_speech_until = -math.inf


def note_speech():
    """Someone is speaking: the antennas hold still, listening or not."""
    global _speech_until
    _speech_until = time.monotonic() + SPEECH_HOLD_S


_goal = None                 # (yaw, pitch) the playing idle move glides toward
_followed_at = -math.inf     # when an idle move last played, so a goal is never set where nothing reads it
FOLLOW_FRESH_S = 0.5


def follow(yaw, pitch):
    """Glide the head and then the body toward (yaw, pitch) with no new move. False when no idle move is playing."""
    global _goal
    if time.monotonic() - _followed_at > FOLLOW_FRESH_S:
        return False
    _goal = (yaw, pitch)
    return True


POSTURE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), posture.FILE)
_liveliness = "calm"       # robot.liveliness: still (breathe only), calm, or lively (wider moves, twice as often)
LIVELY_SIZE, LIVELY_PACE = 1.5, 2.0      # the shared idle layer's steps from calm to lively (bot-host expression/idle)


def set_liveliness(level):
    global _liveliness
    if level in posture.LEVELS:
        _liveliness = level


def idle_at(move_class, create_head_pose, yaw, pitch):
    """What the robot does between moves, around where it is looking: it breathes, shifts a little, and tires when nothing happens.

    It never goes completely still while awake (owner, 2026-12-20). The longer it is quiet the more it sags: the head sinks, the
    breathing slows, the antennas droop. A face or a word brings it up again.

    The breathing is Pollen's own (humane_move.Breath: the head rises and falls 5 mm six times a minute, the antennas sway 15
    degrees at 0.5 Hz), all the time, as the stock app does it. The stock one breathes around straight ahead, which would swing
    the head off the person; this one breathes where the head is aimed. On top come short bursts of a slow nod, a tilt and a
    small look about, at uneven intervals.

    From 2026-12-18 to 2026-12-19 the breathing ran only in 6 second bursts, to rest the motors after a run of motor errors.
    The errors were the governor's read fault (design-lessons.md), not the motion, so the breathing is continuous again.
    """
    class Idle(move_class):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            self._held = kwargs.get("start_antennas")   # where the move before it left the antennas
            self._bursts = []                           # (start, end), made as time passes
            self._cursor = random.uniform(*IDLE_FIRST_S) / TIME_SCALE      # TIME_SCALE is 1 outside tests
            self._breath = humane_move.Breath()
            self._yaw, self._pitch = humane_move.Glider(yaw), humane_move.Glider(pitch)
            self._body = humane_move.Glider(body_target_deg(yaw), humane_move.BODY_FOLLOW_RATE)
            self._ticked = None
            self._sway = None                           # the antenna sway as shown: held while someone speaks
            self._signed = 0.0                          # 0 at rest, 1 showing the antenna sign

        def _envelope(self, t):
            """0 between bursts, rising and falling smoothly (no jump, no speed at either end) inside one."""
            while self._cursor < t + IDLE_BURST_S:
                self._bursts.append((self._cursor, self._cursor + IDLE_BURST_S))
                pace = LIVELY_PACE if _liveliness == "lively" else 1.0
                self._cursor += IDLE_BURST_S + random.uniform(*IDLE_REST_S) / pace / TIME_SCALE
            self._bursts = [b for b in self._bursts if b[1] > t - 1.0]
            for start, end in self._bursts:
                if start <= t < end:
                    return math.sin(math.pi * (t - start) / IDLE_BURST_S) ** 2, t - start
            return 0.0, 0.0

        def evaluate(self, t):
            global _goal, _followed_at
            if self._ticked is None:
                _goal = (yaw, pitch)                    # a new move starts from where it was told to look
            dt = 0.0 if self._ticked is None else max(0.0, min(0.05, t - self._ticked))
            self._ticked, _followed_at = t, time.monotonic()
            _poses.append((_followed_at, self._yaw.pos, self._pitch.pos))
            look_yaw, look_pitch = self._yaw.step(_goal[0], dt), self._pitch.step(_goal[1], dt)
            look_body = self._body.step(body_target_deg(_goal[0]), dt)
            env, u = self._envelope(t)
            hear = listen_step(dt)                      # shared with every other move: see listen_step
            env *= 1.0 - hear                           # no looking about while somebody talks
            import thermal_shed
            hot_still = thermal_shed.SHED.idle_still
            lift, sway = (0.0, 0.0) if hot_still else self._breath.at(t, tired=tiredness())
            size = {"still": 0.0, "lively": LIVELY_SIZE}.get(_liveliness, 1.0)
            sway *= size
            if self._sway is None:
                self._sway = sway
            elif time.monotonic() >= _speech_until:
                self._sway += max(-dt * SWAY_CATCH_RAD_S, min(dt * SWAY_CATCH_RAD_S, sway - self._sway))
            sway = self._sway
            tired = self._breath.tired                  # kept when hot: a jump to the tired pose would be a sudden droop
            env *= 0.0 if hot_still else size * (1.0 - tired)    # the small shifts die down as it tires, and stop when hot
            ramp = max(0.0, min(1.0, t / 3.0))          # antennas glide from where the last move left them to the rest angle
            wave = lambda hz, phase=0.0: math.sin(2 * math.pi * hz * u + phase)
            pose = create_head_pose(
                0, 0, lift,                                                        # breathing
                env * 1.5 * wave(0.1, 2.0) + HEARD_TILT_DEG * hear,                                        # slow tilt
                look_pitch + TIRED_DROOP_DEG * tired * (1.0 - hear) + env * (1.2 * wave(0.12, 1.0) + 0.6 * wave(0.2)),           # slow nod
                look_yaw + env * (2.2 * wave(0.1) + 1.0 * wave(0.17, 2.0)),             # slow look about
                degrees=True)
            droop = 1.0 + 1.5 * tired                  # tired antennas fall further apart
            antennas = np.array([-0.1745 * droop + sway, 0.1745 * droop - sway])
            if self._held is not None:
                ease = ramp * ramp * (3 - 2 * ramp)
                held = np.array(self._held, dtype=float)
                antennas = held + ease * (antennas - held)
            u = (time.monotonic() - _noise_at) / PERK_S
            if 0.0 < u < 1.0 and not hot_still:
                antennas = antennas + math.sin(math.pi * u) ** 2 * (np.array([PERK_ANTENNA, -PERK_ANTENNA]) - antennas)
            antennas = antennas + hear * (np.array([HEARD_ANTENNA, -HEARD_ANTENNA]) - antennas)
            want = 1.0 if time.monotonic() < _sign_until and not hot_still else 0.0
            self._signed += max(-dt / HEARD_EASE_S, min(dt / HEARD_EASE_S, want - self._signed))
            antennas = antennas + humane_move.min_jerk(self._signed) * (_sign_pose - antennas)
            return pose, antennas, math.radians(look_body)

    return Idle


FACE_LEAD_DEG = 20.0       # a face lock asks for at most this far from where the head really is


def face_aim(aim, step, measured):
    """The (yaw, pitch) a face lock asks for next, or None when that would only repeat the last one.

    It builds on what was last asked (see next_aim), but stays within FACE_LEAD_DEG of the measured pose: when the head
    does not follow, the aim stops there, so it never climbs to a limit and the same target is never sent again.
    Each move restarts the idle motion, antennas included, so a move that changes nothing is a visible twitch."""
    want = list(next_aim(aim, step))
    for axis in (0, 1):                 # the head is already asked FACE_STALL_DEG further this way and has not come: no more
        lead = aim[axis] - measured[axis]
        if abs(lead) >= FACE_STALL_DEG and lead * step[axis] > 0:
            want[axis] = aim[axis]
    new = tuple(max(real - FACE_LEAD_DEG, min(real + FACE_LEAD_DEG, value)) for value, real in zip(want, measured))
    new = motion_gate.clamp(*new)
    if abs(new[0] - aim[0]) < FACE_MIN_STEP_DEG and abs(new[1] - aim[1]) < FACE_MIN_STEP_DEG:
        return None
    return new


FACE_MIN_STEP_DEG = 0.5
FACE_STALL_DEG = 15.0      # more than the 9 to 13 degrees the head rests off its pitch; past this it is not following


GLIDING_DEG = 4.0           # further than this from its goal the head is still on the way


def face_goal(aim, step, measured):
    """Where the face lock sends the glide. Still on the way, the sideways look is taken from where the head is, so two looks at
    the same face do not add up and overshoot; once there, face_aim's rules (it knows the head rests off its pitch)."""
    if abs(aim[0] - measured[0]) <= GLIDING_DEG:
        return face_aim(aim, step, measured)
    goal = motion_gate.clamp(max(-YAW_LIMIT_DEG, min(YAW_LIMIT_DEG, measured[0] + step[0])), aim[1])
    return None if abs(goal[0] - aim[0]) < FACE_MIN_STEP_DEG else goal


_poses = collections.deque(maxlen=300)      # (time, yaw, pitch) the glide asked for, a few seconds of it


def pose_at(t):
    """(yaw, pitch) the glide was asking for at time t, or None when no glide has been playing."""
    poses = tuple(_poses)
    if not poses or time.monotonic() - poses[-1][0] > FOLLOW_FRESH_S:
        return None
    for when, yaw, pitch in reversed(poses):
        if when <= t:
            return yaw, pitch
    return poses[0][1], poses[0][2]


class FaceLead:
    """Where a moving face will be shortly: its speed, from one reading to the next, carried a little ahead."""

    def __init__(self):
        self.value = self.at = None
        self.speed = 0.0

    def ahead(self, value, ts):
        gap = None if self.at is None else ts - self.at
        if gap is None or gap <= 0 or gap > LEAD_GAP_S:
            self.speed = 0.0
        else:
            self.speed += 0.5 * ((value - self.value) / gap - self.speed)
        self.value, self.at = value, ts
        return value + max(-LEAD_MAX_DEG, min(LEAD_MAX_DEG, self.speed * LEAD_S))


def follow_goal(aim, step, ts, measured, lead):
    """Where a face lock sends the glide: the look added to where the head was when the frame was taken, so looks made
    while it moves do not add up, then led a little if the face is moving. Without a glide to look back on, face_goal."""
    then = None if ts is None else pose_at(ts - FRAME_AGE_S)
    if then is None:
        return face_goal(aim, step, measured)
    goal = list(aim)
    if step[0]:
        goal[0] = lead.ahead(then[0] + step[0], ts)
    if step[1]:
        goal[1] = then[1] + step[1]
    goal = [max(real - FACE_LEAD_DEG, min(real + FACE_LEAD_DEG, value)) for value, real in zip(goal, measured)]
    goal = motion_gate.clamp(max(-YAW_LIMIT_DEG, min(YAW_LIMIT_DEG, goal[0])), goal[1])
    if abs(goal[0] - aim[0]) < FACE_MIN_STEP_DEG and abs(goal[1] - aim[1]) < FACE_MIN_STEP_DEG:
        return None
    return goal


def next_aim(aim, step):
    """The next (yaw, pitch) to ask for. It builds on what was last asked, not on where the head is: the head
    settles about 9 degrees higher than told, so measuring from it repeats the same correction for ever."""
    return (max(-YAW_LIMIT_DEG, min(YAW_LIMIT_DEG, aim[0] + step[0])), max(motion_gate.PITCH_MIN_DEG, min(motion_gate.PITCH_MAX_DEG, aim[1] + step[1])))


_last_move_s = 0.0


def move_seconds():
    """How long the last move_head takes per segment after the gate's limits; callers wait this long, not the time they asked for."""
    return _last_move_s


def move_head(robot, manager, yaw, pitch, duration, together=False, limit=True, source="unnamed"):
    """Look at yaw: the head leads and arrives first, the body follows until it faces the same way, and both stay there.

    One move, shaped by humane_move.Turn (together is kept so callers do not break). A move asked while another is under way
    carries the head's speed on, so a voice turn and the face refinement after it make one pan.
    limit is kept so callers do not break and is ignored: plan_move caps every move at FREE_MOVE_MAX_DEG and
    FREE_MOVE_DEG_PER_S. source names the mover in the log line printed once the moves are queued."""
    global _last_move_s
    import handling_watch
    _last_move_s = 0.0
    if handling_watch.blocked():
        return yaw, pitch       # held or lying down: no head or body move is queued, whoever asked
    global _under_way
    pose = robot.get_current_head_pose()
    now_yaw, now_pitch = humane_move.pose_yaw_pitch(pose)
    yaw, pitch, duration = plan_move(now_yaw, now_pitch, yaw, pitch, duration, source)
    if source == "face lock" and follow(yaw, pitch):
        _last_move_s = 0.0                          # nothing to wait for: the next look may steer it again
        return yaw, pitch
    joints = robot.get_current_joint_positions()
    antennas, body_yaw = joints[1], joints[0][0]
    from reachy_mini_conversation_app.dance_emotion_moves import GotoQueueMove
    from reachy_mini.utils import create_head_pose
    started = time.monotonic()
    body_deg = math.degrees(body_yaw)
    turn = humane_move.Turn(now_yaw, yaw, now_pitch, pitch, body_deg, body_target_deg(yaw), seconds=duration,
                            speed0=head_speed_now(started))
    duration = _last_move_s = turn.head_s           # callers wait until the head is there; the body settles after it
    _under_way = (started, turn)
    target = create_head_pose(0, 0, 0, 0, pitch, yaw, degrees=True)
    body = math.radians(body_target_deg(yaw))
    manager.clear_move_queue()      # drop an earlier hold, or this move waits behind it
    manager.queue_move(turning(GotoQueueMove, create_head_pose, turn, antennas)(
        target_head_pose=target, start_head_pose=pose, target_antennas=antennas, start_antennas=antennas,
        target_body_yaw=body, start_body_yaw=body_yaw, duration=turn.seconds))
    idle = idle_at(GotoQueueMove, create_head_pose, yaw, pitch)     # then stay there, alive, until the next move
    manager.queue_move(idle(target_head_pose=target, start_head_pose=target, target_antennas=antennas,
                            start_antennas=antennas, target_body_yaw=body, start_body_yaw=body, duration=float("inf")))
    if source != "outside":
        print(f"{time.strftime('%H:%M:%S')} {move_log(source, now_yaw, yaw, pitch, duration, now_pitch)}", file=sys.stderr, flush=True)
    return yaw, pitch


def scene_seconds():
    """How often a frame goes up; AGENT_HOME_SCENE_S overrides the five second default."""
    value = env_value("AGENT_HOME_SCENE_S", 5.0)
    return value if value > 0 else 5.0


ASK_TURN_WAIT_S = 0.6            # time for the turn that the speech causes to reach the body helper
ASK_MAX_WAIT_S = 3.0             # never hold the picture longer than this; Home is waiting to answer


def ask_delay(now, settled_at):
    """How long to hold the picture someone asked about, so it is taken after the head has arrived."""
    return min(ASK_MAX_WAIT_S, max(ASK_TURN_WAIT_S, settled_at - now))


def wait_for_light(camera, stopping, pause=0.3, warm_s=None):
    """Waits until the camera gives more than a black picture, but no longer than warm_s: the room may be dark."""
    if not hasattr(camera, "get_frame"):
        return True                                # no raw picture to judge
    until = time.monotonic() + (CAMERA_WARM_S if warm_s is None else warm_s)
    while time.monotonic() < until:
        try:
            frame = camera.get_frame()
            if frame is not None and frame[::8, ::8].mean() >= DARK_MEAN:
                return True
        except Exception:
            return True                            # no raw picture to judge: send what there is
        if stopping.wait(pause):
            return False
    return True


SPEAKING_FRAMES = 5             # pictures sent while somebody talks, so Home can see whose mouth is moving
SPEAKING_GAP_S = 0.3


PICTURE_ROUTE = "/api/devices/me/vision"


def send_picture(base, cookie, query, jpeg, timeout=15.0):
    """The one POST of a picture to Home. `query` is the part after the "?". Returns the open answer; the caller closes it and decides
    what a failure means (an HTTPError or OSError is raised as urllib raises it)."""
    target = home_ports.HomePorts(base).base_for("vision")
    request = urllib.request.Request(f"{target}{PICTURE_ROUTE}?{query}", data=jpeg, method="POST",
                                     headers={"Content-Type": "image/jpeg", "Cookie": cookie, "Origin": target})
    return urllib.request.urlopen(request, timeout=timeout, context=home_pair.ssl_context())


def send_speaking_frames(camera, base, cookie, stopping, robot=None):
    """A few quick pictures of the one person who just started talking. Home keeps none of them; a failure is not worth a retry."""
    for _ in range(SPEAKING_FRAMES):
        if stopping.wait(SPEAKING_GAP_S):
            return
        jpeg = camera.get_frame_jpeg()
        if not jpeg:
            return
        pose = None
        if robot is not None:
            head_pose = humane_move.pose_yaw_pitch(robot.get_current_head_pose())
            pose = Pose(head_pose[0], head_pose[1], math.degrees(robot.get_current_joint_positions()[0][0]), True)
        try:
            _mind_reply(send_picture(base, cookie, _scene_picture_query(picture_query("speaking", pose)), jpeg, timeout=10.0))
        except Exception:
            return


def picture_after_turn(look_now, turned, delay, searching=None):
    """Once the head has arrived, ask for a picture of what it now faces."""
    def arrived():
        if searching is not None:
            searching.clear()
        turned.set()
        look_now.set()
    timer = threading.Timer(delay, arrived)
    timer.daemon = True
    timer.start()


def start_voice_search(searching, explicit=False, now=None):
    """Hold camera frames while an addressed voice search gets under way."""
    searching.set()
    return True, (time.monotonic() if now is None else now) - (LOOK_CONFIRM_S if explicit else 0.0), explicit


def finish_voice_search(searching, look_now, turned):
    """Release the camera hold and request a frame from the new view."""
    searching.clear()
    turned.set()
    look_now.set()


def trace_frame(kind, status, posted_at, held_s):
    """One timing row per picture in the turn trace: when, which kind, how long Home took. Never the picture. Off unless AGENT_TURN_TRACE is set."""
    mind_tap.event("sense", "frame_status", lambda: f"{kind}; HTTP {status}; {round((time.perf_counter() - posted_at) * 1000)} ms", reason="camera report")
    path = os.environ.get("AGENT_TURN_TRACE")
    if not path:
        return
    try:
        row = {"t": round(time.time(), 2), "frame": kind, "status": status,
               "post_ms": round((time.perf_counter() - posted_at) * 1000), "held_ms": None if held_s is None else round(held_s * 1000)}
        with open(path, "a") as out:
            out.write(json.dumps(row) + "\n")
    except Exception:
        pass                                   # a diagnostic must never affect the camera


def head_above(reply):
    """True when Home's boxes show a person running off the top of the picture. "Someone is in view" is not enough: they may
    be sitting, turned away or far off, and then there is nothing above to look at."""
    seen = reply.get("seen")
    for item in (seen.get("objects") or []) if isinstance(seen, dict) else []:
        box = item.get("box") if isinstance(item, dict) else None
        if item.get("label") == "person" and not item.get("uncertain") and isinstance(box, list) and len(box) == 4 and box[1] <= HEAD_ABOVE_TOP:
            return True
    return False


def _mind_seen(reply):
    """Report Home's optional scene summary only during an open Mind watch."""
    try:
        if not mind_tap._watch():
            return
        seen = json.loads(reply).get("seen")
        if not isinstance(seen, dict):
            return
        names = seen.get("names", [])
        if isinstance(names, list) and names:
            mind_tap.emit("think", "names", "Names: " + ", ".join(str(x) for x in names)[:280])
        objects = seen.get("objects", [])
        if isinstance(objects, list) and objects:
            def object_summary():
                labels = [f"{item.get('label')} ({item.get('count', 1)})" for item in objects if isinstance(item, dict) and isinstance(item.get("label"), str)]
                return ("Objects: " + ", ".join(labels))[:300]
            boxes = []
            for item in objects:
                box = item.get("box") if isinstance(item, dict) else None
                if not isinstance(box, list) or len(box) != 4:      # Home sends [x, y, w, h], each a share of the picture
                    continue
                boxes.append({"label": str(item.get("label", "object"))[:80], **dict(zip("xywh", box))})
            if boxes:
                mind_tap.emit("think", "objects", object_summary(), boxes=boxes[:30])
            else:
                mind_tap.emit("think", "objects", object_summary())
        room = seen.get("room")
        if isinstance(room, str) and room.strip():
            mind_tap.emit("think", "room", "Room: " + room.strip()[:294])
    except Exception:
        pass


def _mind_reply(response):
    """Close a picture reply, reading it first only when the Mind page is watching."""
    try:
        if mind_tap._watch():
            _mind_seen(response.read())
    finally:
        response.close()


def _scene_picture_query(query):
    """Add the optional seen reply only while the Mind page is watching."""
    try:
        if mind_tap._watch():
            return query + "&mind=1"
    except Exception:
        pass
    return query


def run_camera(camera, base, cookie, stopping, robot=None, commands=None, stopped=None, look_now=None, settled=None, count=None, wake=None, turned=None, searching=None, find_requests=None, find_wakeup=None, find_generation=None):
    """Post a frame to Home on its own clock, so motion never waits on the network.

    wake is the event an ask sets: the wait between background pictures ends the moment it is set, so
    the asked picture is taken when speech starts and not after the period has run out.
    """
    period = scene_seconds()
    succeeded = False
    last_look_up = None           # monotonic time of the last queued look_up, if any
    first = True
    look_up_run = 0               # look_up commands queued since a face was seen or person went false
    last_asked_at = None          # monotonic time of the last posted ask frame, if any
    heard_at = 0.0                # when that ask was heard, on the trace's own clock
    due = None                    # monotonic time the next background picture is due, while a wait is running
    last_frame_at = None
    latest_find = find_generation if find_generation is not None else [0]

    def current_pose():
        if robot is None:
            return None
        try:
            head_pose = humane_move.pose_yaw_pitch(robot.get_current_head_pose())
            body_yaw = math.degrees(robot.get_current_joint_positions()[0][0])
            return Pose(head_pose[0], head_pose[1], body_yaw, settled is None or time.monotonic() >= settled())
        except Exception:
            return None
    while not stopping.is_set():
        mind_tap.tick()
        if find_requests is not None:
            try:
                find = find_requests.get_nowait()
                if find[0] != latest_find[0]:
                    continue
                if look_now is not None:
                    look_now.clear()
                if isinstance(find[3], str):                  # a refusal: (seq, aim_id, clamped, "held"), no picture
                    mind_tap.event("do", "find_request", "taken", reason="head refused")
                    aim_id, clamped, blocked = find[1:]
                    try:
                        send_picture(base, cookie, picture_query("find", aim_id=aim_id, clamped=clamped, blocked=blocked), b"").close()
                    except Exception as exc:
                        print(f"find upload failed: {type(exc).__name__}", file=sys.stderr, flush=True)
                    continue
                mind_tap.event("do", "find_request", "taken")
                seq, aim_id, clamped, pose = find
                while not stopping.is_set() and seq == latest_find[0] and (settled is not None and time.monotonic() < settled()):
                    stopping.wait(0.05)
                if seq != latest_find[0]:
                    continue
                jpeg = camera.get_frame_jpeg() if camera is not None else None
                if jpeg and seq == latest_find[0]:
                    actual = pose() if callable(pose) else pose
                    query = _scene_picture_query(picture_query("find", actual, aim_id, clamped))
                    try:
                        _mind_reply(send_picture(base, cookie, query, jpeg))
                    except Exception as exc:
                        print(f"find upload failed: {type(exc).__name__}", file=sys.stderr, flush=True)
                continue
            except queue.Empty:
                pass
        asked = arrived = False
        if look_now is not None and look_now.is_set():
            look_now.clear()
            now = time.monotonic()
            arrived = turned is not None and turned.is_set()      # the head just got there: the last picture is of elsewhere
            if arrived:
                turned.clear()
            if arrived or (succeeded and (last_asked_at is None or now - last_asked_at >= LOOK_NOW_GAP_S)):
                asked = True      # someone started talking: post now instead of waiting out the period
                heard_at = time.perf_counter()
                last_asked_at = now
            else:
                trace_frame("ask_skipped", None, time.perf_counter(), None)
        pause, first = (0.0 if asked else min(period, FIRST_FRAME_S) if first else period), False
        if wake is None:
            if stopping.wait(pause):
                break
        else:
            now = time.monotonic()
            due = now + pause if due is None else due      # a wait an ask cut short keeps its own deadline
            if not asked:
                wake.wait(max(0.0, due - now))
            if stopping.is_set():
                break
            if not asked and look_now is not None and look_now.is_set():
                continue                                   # speech started mid-wait: that picture goes first
            due = None
        if asked and not arrived and settled is not None:
            started = time.monotonic()
            looking = False
            if count is not None:
                try:
                    looking = count() > 0 and settled() <= started      # already on them: take it now
                except Exception:
                    pass
            if not looking and stopping.wait(ask_delay(started, settled())):
                break
            late = settled() - time.monotonic()            # the turn may have started while we waited
            if late > 0 and stopping.wait(min(late, started + ASK_MAX_WAIT_S - time.monotonic())):
                break
        import thermal_shed
        vision_hz = thermal_shed.SHED.vision_hz
        if vision_hz < 5.0 and not thermal_shed.SHED.background_due(
                time.monotonic(), last_frame_at, urgent=asked or arrived):
            if stopping.wait(max(0.01, 1.0 / vision_hz - (time.monotonic() - (last_frame_at or time.monotonic())))):
                break
            continue
        if not succeeded and camera is not None and not wait_for_light(camera, stopping):
            break
        jpeg = camera.get_frame_jpeg() if camera is not None else None
        if not jpeg:
            continue
        if vision_hz < 5.0:
            last_frame_at = time.monotonic()
        kind, posted_at = ("ask" if asked else "scene"), time.perf_counter()
        held_s = posted_at - heard_at if asked else None      # speech start to the picture being taken
        try:
            people = None
            if count is not None:
                try:
                    people = count()        # with 0, Home will not claim to see anyone
                except Exception:
                    pass
            query = "purpose=ask" if asked else "purpose=scene"
            pose = current_pose()
            if pose is not None:
                query += "&" + urllib.parse.urlencode(pose.query())
            query = _scene_picture_query(query)
            if commands is not None and "mind=1" not in query:
                query += "&mind=1"        # the boxes are what says a head is above the picture
            if people is not None:
                query += f"&people={min(20, people)}"
            with send_picture(base, cookie, query, jpeg, timeout=30.0) as response:
                body = response.read()
                _mind_seen(body)
                trace_frame(kind, response.status, posted_at, held_s)
                if not succeeded:
                    succeeded = True
                    print(f"scene upload succeeded: {response.status}", file=sys.stderr, flush=True)
                if robot is not None and commands is not None:
                    try:
                        reply = json.loads(body)
                        person = head_above(reply)
                        detected = robot.get_tracked_face(wait=False).detected
                        if person and not detected:
                            now = time.monotonic()
                            if (last_look_up is None or now - last_look_up >= LOOK_UP_GAP_S) and look_up_run < LOOK_UP_MAX_RUN:
                                last_look_up = now
                                look_up_run += 1
                                commands.put("look_up")
                        elif detected or not person:
                            look_up_run = 0
                    except Exception:
                        pass                          # an unreadable reply or face report just means no look_up
            if asked and people == 1:       # on their own thread: the next picture must not wait for these
                threading.Thread(target=send_speaking_frames, args=(camera, base, cookie, stopping, robot), daemon=True).start()
        except urllib.error.HTTPError as exc:
            trace_frame(kind, exc.code, posted_at, held_s)
            if exc.code == 403:
                print("scene uploads stopped after HTTP 403; check the device token", file=sys.stderr, flush=True)
                if stopped is not None:
                    stopped.set()
                return
            if exc.code in (429, 503):       # Home is busy or restarting: nothing went wrong
                continue
            print(f"scene upload failed: HTTP {exc.code}", file=sys.stderr, flush=True)
        except Exception as exc:
            trace_frame(kind, 0, posted_at, held_s)
            print(f"scene upload failed: {type(exc).__name__}", file=sys.stderr, flush=True)


def send_shared_look(camera, base, cookie, stopping, yaw, wait_s, robot=None):
    """HUM-84/HUM-86: one scene picture of where the person was looking, taken once the glance has arrived, delivered once."""
    import shared_look_runner
    if stopping.wait(wait_s):
        return
    jpeg = camera.get_frame_jpeg()
    if not jpeg:
        return

    def post():
        head_pose = humane_move.pose_yaw_pitch(robot.get_current_head_pose()) if robot is not None else (0.0, 0.0)
        body_yaw = math.degrees(robot.get_current_joint_positions()[0][0]) if robot is not None else 0.0
        pose = Pose(head_pose[0], head_pose[1], body_yaw, True)
        query = _scene_picture_query(picture_query("shared_look", pose) + f"&bearing_deg={yaw:.0f}")
        with send_picture(base, cookie, query, jpeg) as response:
            _mind_seen(response.read())

    shared_look_runner.deliver_shared_look(post, stopping, yaw, lambda line: print(line, file=sys.stderr, flush=True))


GESTURE_CUES = ("nod", "perk")      # the cues Home's notify_gesture can ask for (notify_gesture.CUES)


def cue_command(item):
    """The body command ("cue", name, bearing_rad) a line from the client asks for, or None. A sound brings the yaw it came from."""
    if item.get("command") == "cue":
        return ("cue", item.get("cue"), item.get("bearing_rad"))
    if item.get("command") == "gesture":
        return ("cue", item.get("name"), None) if item.get("name") in GESTURE_CUES else None
    if item.get("command") == "show":
        return ("show", item)
    if item.get("command") == "startle":
        return ("cue", "startle", None)
    if item.get("command") == "sound":
        yaw = item.get("yaw_deg")
        if isinstance(yaw, bool) or not isinstance(yaw, (int, float)) or not math.isfinite(yaw):
            return None
        return ("cue", "sound", math.pi / 2 - math.radians(max(-YAW_LIMIT_DEG, min(YAW_LIMIT_DEG, float(yaw)))))
    return None


def cues_ready_line():
    """The one start line that says which cues this body can play, so a log reader can tell a missing handler from a quiet day."""
    return "cues ready: " + ", ".join(("startle", "sound", "greet") + GESTURE_CUES)


def run_due_cues(cues, head_owner, robot, manager, now):
    """Perform the cue steps that are due, each asked of the one head owner. Returns the aim after them, or None when none ran.

    A look-about's first step may be refused when a face is held. The glance Home asks for (sound) uses the cue owner, a startle does not; the step back is always allowed."""
    kind = cues.kind
    steps = cues.due(now)
    aim = None
    ran = False
    for index, step in enumerate(steps):
        outward = kind in home_gestures.GLANCES + ("startle",) and step[0] == "head" and index == 0
        source = ({"sound": "cue", "startle": "sound"}.get(kind, "glance")) if outward else "cue"
        mind_tap.event("do", "head_move", lambda: "cue step " + " ".join(str(v) for v in step) + f"; source {source}")
        refusal = getattr(head_owner, "refusal", lambda *_args: None)
        if refusal(source, now, step[1] - head_owner.aim[0]) is not None:
            continue
        aim = head_owner.run(source, lambda step=step: home_gestures.perform(step, robot, manager), now=now, change_deg=step[1] - head_owner.aim[0])
        ran = True
        if index == 0 and not getattr(cues, "announced", True):
            cues.announced = True
            print(f"{time.strftime('%H:%M:%S')} cue: {kind}" + (f" ({cues.why})" if getattr(cues, "why", None) else "") + " ran", file=sys.stderr, flush=True)
    return aim if ran else None


TIME_SCALE = env_value("AGENT_TIME_SCALE", 1.0)    # tests only: the idle look-about schedule runs this many times faster


def idle_gaze_step(gaze, cues, hold, aim, now, busy, interest_on=False, idle_still=False):
    """Start a slow look about when the robot is awake and idle: no face held, nothing under way. True when one started."""
    if idle_still or _liveliness == "still" or interest_on or busy or cues.active() or hold.holding(now) or room_is_empty():        # interest_on (robot.gaze_interest, HUM-95): no random look about or look back to an empty place
        return False
    started = []
    seam = gaze_mod.ReachyGaze(lambda _kind, yaw, seconds: started.append(cues.start("about", yaw, aim, now, hold=seconds) is None))
    idle_gaze.tick(gaze, seam, now * TIME_SCALE, aim[0])          # the shared policy decides when; the seam starts the cue
    return bool(started and started[0])


def main():
    print(f"{time.strftime('%H:%M:%S')} {cues_ready_line()}", file=sys.stderr, flush=True)
    calm_stock_breathing()
    stopping = threading.Event()
    commands = queue.Queue()

    signal.signal(signal.SIGTERM, lambda *_: stopping.set())

    def report(feature, exc):
        print(f"{feature} failed to start: {type(exc).__name__}", file=sys.stderr, flush=True)

    audio_frames = queue.Queue(maxsize=4)
    gaze_interest = threading.Event()  # robot.gaze_interest (HUM-95): set means no random looks about, only looks at detected things
    if os.environ.get("AGENT_GAZE_INTEREST") == "1":
        gaze_interest.set()
    look_now = threading.Event()      # set when speech starts: the camera thread posts a frame at once
    turned = threading.Event()        # set with it when the head has just arrived somewhere new
    searching = threading.Event()     # set while it looks around for you: no picture goes to Home
    hands_on = threading.Event()      # robot.hand_gestures (HUM-95), off unless Home turned it on
    if os.environ.get("AGENT_HAND_GESTURES") == "1":
        hands_on.set()
    stare_on = threading.Event()      # robot.wake.stare, off unless Home turned it on
    stare_level = ["medium"]          # robot.wake.stare_sensitivity: low, medium or high
    if os.environ.get("AGENT_WAKE_STARE") == "1":
        stare_on.set()
        stare_level[0] = os.environ.get("AGENT_WAKE_STARE_SENSITIVITY") or "medium"
    set_liveliness(posture.Posture(POSTURE_PATH, log=lambda line: print(line, file=sys.stderr, flush=True)).liveliness)
    follow_on = threading.Event()     # robot.follow_gaze (HUM-84), off unless Home turned it on
    follow = {"picture": False, "quiet": {}}
    if os.environ.get("AGENT_FOLLOW_GAZE"):
        said = json.loads(os.environ["AGENT_FOLLOW_GAZE"])
        follow.update(picture=said.get("picture") is True, quiet=said.get("quiet") or {})
        if said.get("on") is True:
            follow_on.set()
    smile_on = threading.Event()
    if os.environ.get("AGENT_SMILE_REFLEX") == "1":
        smile_on.set()

    def read_audio():
        while not stopping.is_set():
            try:
                line = sys.stdin.readline()
                if not line:
                    stopping.set()
                    return
                item = json.loads(line)
                note_presence()                       # Home is talking to this robot: somebody is around
                if item.get("command") == "turn_to":
                    try:
                        yaw = float(item["yaw"])
                    except (KeyError, TypeError, ValueError):
                        continue
                    commands.put(("turn_to", yaw, bool(item.get("clear")), bool(item.get("lock"))))
                elif item.get("command") in MOVE_COMMANDS:
                    commands.put((item["command"], item))
                elif item.get("command") == "gaze_interest":
                    (gaze_interest.set if item.get("on") is True else gaze_interest.clear)()
                elif item.get("command") == "hand_gestures":
                    (hands_on.set if item.get("on") is True else hands_on.clear)()
                elif item.get("command") == "stare":
                    (stare_on.set if item.get("on") is True else stare_on.clear)()
                    level = item.get("sensitivity")
                    if isinstance(level, str) and level in ("low", "medium", "high"):
                        stare_level[0] = level
                elif item.get("command") == "smile_reflex":
                    (smile_on.set if item.get("on") is True else smile_on.clear)()
                elif item.get("command") == "follow_gaze":
                    follow["picture"] = item.get("picture") is True
                    quiet = item.get("quiet")
                    follow["quiet"] = quiet if isinstance(quiet, dict) else {}
                    (follow_on.set if item.get("on") is True else follow_on.clear)()
                elif item.get("command") == "liveliness":
                    set_liveliness(item.get("level"))
                elif item.get("command") == "look_now":
                    turned.set()
                    look_now.set()
                elif item.get("command") in ("cue", "sound", "startle", "gesture", "show"):
                    queued = cue_command(item)
                    if queued is not None:
                        commands.put(queued)
                elif item.get("command") == "noise":
                    perk_antennas()
                elif item.get("command") == "sign":
                    show_sign(item.get("state"))
                elif item.get("command") == "scan":
                    commands.put(("scan", item.get("yaw"), item.get("explicit") is True))
                elif item.get("command") in ("listen_on", "listen_off"):
                    # Applied here, not in the movement loop: the pose starts the moment Home listens, whatever the head is doing.
                    set_listening_pose(item["command"] == "listen_on", str(item.get("why") or ""), item.get("hold_s"))
                elif item.get("command") in COMMANDS:
                    commands.put(item["command"])
                elif item.get("command") == "audio":
                    try:
                        audio_frames.put_nowait((item["play_at_ns"], bytes.fromhex(item["pcm"])))
                    except queue.Full:
                        try:
                            audio_frames.get_nowait()
                        except queue.Empty:
                            pass
                        audio_frames.put_nowait((item["play_at_ns"], bytes.fromhex(item["pcm"])))
            except Exception:
                continue

    # The audio producer never waits on the motion process or its command socket.
    threading.Thread(target=read_audio, daemon=True).start()

    from reachy_mini import ReachyMini
    from reachy_mini.daemon.commands import SetSpeechOffsetsCmd, SetWobblingCmd
    from reachy_mini.motion.head_wobbler import HeadWobbler

    base = os.environ["AGENT_HOME_URL"].rstrip("/")
    cookie = os.environ["AGENT_HOME_COOKIE"]
    acquire_media()
    robot = open_robot(lambda **kwargs: ReachyMini(connection_mode="localhost_only", log_level="ERROR", **kwargs))
    cap_set_target(robot)     # before anything can move: every target from here on passes the speed ceiling
    camera = None
    mind_camera_stop = []     # filled to stop the Mind page's picture thread (not an Event: tests count the helper's events)
    mind_camera_thread = None
    wobbler = None
    manager = None
    try:
        # Use the daemon camera IPC only. The audio devices stay owned by Home's ALSA streams.
        try:
            camera = robot.media
        except Exception as exc:
            report("camera", exc)
            camera = None
        if camera is not None and hasattr(camera, "get_frame"):
            from maipai_bot_host.presence import wake_blink
            threading.Thread(target=wake_blink.watch, args=(camera.get_frame, stopping, DARK_MEAN, "/tmp/maipai-vision-ask", "/tmp/maipai-vision-clear"),
                             daemon=True).start()
        if camera is not None:
            def mind_camera_feed():
                try:
                    while not mind_camera_stop:
                        try:
                            if mind_tap._watch():
                                mind_tap.frame(camera.get_frame_jpeg())
                        except Exception:
                            pass
                        time.sleep(0.5)
                except Exception:
                    pass
            mind_camera_thread = threading.Thread(target=mind_camera_feed, daemon=True)
            mind_camera_thread.start()
        wobbler = HeadWobbler(
            lambda offsets: robot.client.send_command(SetSpeechOffsetsCmd(offsets=list(offsets))),
            sample_rate=16000,
        )
        wobbler.start()
        try:
            robot.client.send_command(SetWobblingCmd(enabled=True))
        except Exception as exc:
            report("wobble", exc)
        # The stock conversation app owns the body: it breathes when idle and drives set_target at 100 Hz.
        # The daemon only finds faces here (see DETECT_WEIGHT); head and body moves go through the manager, and the
        # antennas move with it, so there is no set_target_antenna_joint_positions call of our own to keep in step.
        try:
            from reachy_mini_conversation_app.moves import MovementManager
            manager = MovementManager(current_robot=robot)
            manager.start()
            # Off first: the kit closes the camera while asleep, and the finder keeps its dead connection until it restarts.
            robot.stop_head_tracking()
            robot.start_head_tracking(weight=DETECT_WEIGHT)   # not the manager's: it would hand the head over
        except Exception as exc:
            report("movement manager", exc)
            manager = None
        head = [0.0]              # monotonic time the current head move is done, shared with the camera
        detector = None
        try:
            from reachy_mini.vision.face_detector import FaceDetector
            detector = FaceDetector()
        except Exception as exc:
            report("face count", exc)

        live = head_control.LiveFace()    # an answer the finder keeps repeating is nobody: never say a face is in view

        if camera is not None:
            try:
                import hand_gestures
                from maipai_bot_host.presence.hand_gestures import HandGestureDetector

                feed = hand_gestures.HandFeed(
                    ReadPacer().paced(camera.get_frame_jpeg), lambda jpeg: hand_gestures.post_hands(base, cookie, jpeg), HandGestureDetector(),
                    lambda name: commands.put("greet" if name == "wave" else "palm"),
                    lambda: count_faces() > 0 and not searching.is_set())
                threading.Thread(target=feed.run, args=(hands_on, stopping), daemon=True).start()
            except ImportError as exc:
                report("hand gestures", exc)

            if detector is not None and os.environ.get("AGENT_APPROACH") == "1":
                def read_width():
                    frame = camera.get_frame()
                    return None if frame is None else face_width(detector, frame)

                threading.Thread(target=approach_watch, args=(read_width, stopping), daemon=True).start()

            def run_stare():
                while not stopping.is_set() and not stare_on.wait(1.0):
                    pass                     # nothing of this runs while the setting is off
                if stopping.is_set():
                    return
                try:
                    import stare_feed
                    pacer = ReadPacer()
                    feed = stare_feed.StareFeed(pacer.paced(lambda: stare_feed.raw_picture(camera.get_frame())), stare_feed.default_worker,
                                                lambda: tell_home(),
                                                lambda: count_faces() > 0 and not searching.is_set())
                    feed.run(stare_on, lambda: stare_level[0], stopping)
                except Exception as exc:
                    report("look to wake", exc)

            def tell_home():
                print("stare: looked at", file=sys.stderr, flush=True)
                tell_client("stare")

            threading.Thread(target=run_stare, daemon=True).start()

        def live_face():
            return live.reading(face_target(), time.monotonic())

        def count_faces():
            return 0 if live_face() is None else 1     # the finder steers to one face; 0 means it sees nobody

        if detector is not None and manager is not None:
            searching.set()
        find_requests = queue.Queue()
        find_generation = [0]
        threading.Thread(target=run_camera, args=(camera, base, cookie, stopping, robot, commands),
                         kwargs={"look_now": look_now, "wake": look_now, "turned": turned, "searching": searching,
                                 "settled": lambda: head[0], "count": count_faces, "find_requests": find_requests,
                                 "find_generation": find_generation}, daemon=True).start()
        wobbling = True
        last_command = None
        last_turn_at = None       # monotonic time of the last queued turn_to, if any
        turn_until = 0.0          # a big turn queued by turn_to is under way until then (a cue's busy time does not count)
        busy_until = 0.0          # no face steering while a move is under way
        face_steer = FaceSteer(chasing=True)
        face_lead = FaceLead()
        aim = humane_move.pose_yaw_pitch(robot.get_current_head_pose())      # what was last asked of the head
        search = Search()
        recenter = Recenter(start=time.monotonic())
        outside = OutsideMove()      # another program moving the head: follow it instead of fighting it
        spoken = CommandPlan()    # moves Home asked for by voice
        pending_find = None
        spoken.aim_seq = 0
        last_face_seen = None     # monotonic time of the last face the camera found, for the voice scan's 60 s rule
        looked_up_at = None       # monotonic time of a look up still waiting to find somebody
        scan_wanted = False       # someone spoke to her: look for them if no face is in view
        voice_yaw = scan_since = None
        scan_explicit = False
        cues = home_gestures.CueRunner()
        show = body_show.Show()        # a reply's mood, gestures, dance and taught moves
        think_at = None           # when the thinking glance is due
        smile_events = queue.SimpleQueue()
        smile_reflex = None
        smile_reader = None     # the smile read's helper, made with the reflex; its reads run beside the loop
        look_runner = None        # HUM-84, made when robot.follow_gaze is first on
        look_reads = None         # ... with the thread that reads the faces for it
        gaze = gaze_mod.Gaze(now=time.monotonic() * TIME_SCALE)      # slow looks about while awake and idle
        eye_contact = idle_rhythm.EyeContact() if os.environ.get("AGENT_EYE_RHYTHM") == "1" else None
        glances = idle_rhythm.Glances(time.monotonic() * TIME_SCALE) if os.environ.get("AGENT_IDLE_TIMING") == "1" else None
        hold = home_hold.FaceHold()     # the face the robot is looking at, so a voice from elsewhere does not pull it away
        head_owner = head_control.yield_to_aim(head_control.HeadController(hold, move_head, aim, arbiter=head_control.arbiter()), spoken.aim_held)    # every head move is asked of it
        next_face_at = 0.0
        scan_from = time.monotonic() + SCAN_AFTER_WAKE_S
        scan = make_wake_scan(detector)           # None unless robot.scan (AGENT_SCAN) is on
        while not stopping.is_set():
            while True:
                try:
                    play_at_ns, pcm = audio_frames.get_nowait()
                except queue.Empty:
                    break
                wobbler.feed(np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0, play_at_ns)
            while True:
                try:
                    command = commands.get_nowait()
                except queue.Empty:
                    break
                name = command[0] if isinstance(command, tuple) else command
                recenter.activity(time.monotonic())
                if name == "scan":
                    if spoken.aim_held(time.monotonic()):
                        print(f"{time.strftime('%H:%M:%S')} turn: not scanning (holding Home's aim)", file=sys.stderr, flush=True)
                        continue
                    asked = command[1] if isinstance(command, tuple) else None
                    scan_explicit = bool(command[2]) if isinstance(command, tuple) and len(command) > 2 else False
                    voice_yaw = float(asked) if isinstance(asked, (int, float)) else None
                    mind_tap.activity("searching", "head owner started a search")
                    scan_wanted, scan_since, scan_explicit = start_voice_search(
                        searching, scan_explicit, time.monotonic())
                    continue
                if name in MOVE_COMMANDS:
                    now = time.monotonic()
                    item = command[1]
                    head_owner.release_lock()
                    cues.cancel()
                    search.steps = []
                    scan = None                  # a spoken move replaces anything the robot was doing on its own
                    here = humane_move.pose_yaw_pitch(robot.get_current_head_pose())
                    if name == "aim":
                        parsed = parse_aim({"type": "command", "name": "aim", **item}, AimLimits(
                            -YAW_LIMIT_DEG, YAW_LIMIT_DEG, motion_gate.PITCH_MIN_DEG, motion_gate.PITCH_MAX_DEG,
                            FREE_MOVE_DEG_PER_S))
                        if parsed is None:
                            continue
                        cues.cancel()
                        hold.clear()
                        search.steps = []
                        scan = None
                        spoken.aim(here, parsed.yaw_deg, parsed.pitch_deg, parsed.max_deg_per_s, parsed.hold_s, now)
                        # The aim starts at once, whatever voice turn or search was under way, and nothing of it is left.
                        busy_until, turn_until = min(busy_until, now), 0.0
                        scan_wanted = scan_explicit = False
                        searching.clear()
                        spoken.aim_seq += 1
                        find_generation[0] = spoken.aim_seq
                        pending_find = (parsed.aim_id, parsed.clamped)
                        import handling_watch
                        if handling_watch.blocked():
                            spoken._release()
                            blocked = "held"
                            find_requests.put((spoken.aim_seq, parsed.aim_id, parsed.clamped, blocked))
                            look_now.set()
                            pending_find = None
                        elif manager is None:
                            spoken._release()
                            pending_find = None
                    elif name == "turn_by":
                        spoken.turn_by(here[0], item.get("yaw_deg", 0.0), item.get("max_deg_per_s"), now)
                    elif name == "look_by":
                        spoken.look_by(here, item.get("yaw_deg", 0.0), item.get("pitch_deg", 0.0), item.get("max_deg_per_s"), now)
                    elif name == "face_front":
                        spoken.face_front(here, item.get("max_deg_per_s"), now)
                    else:
                        spoken.hold_still(now, item.get("seconds", 30.0))
                        if manager is not None:
                            manager.clear_move_queue()
                            aim = head_owner.move(robot, manager, here[0], here[1], 0.4, source="spoken hold")   # stay exactly here
                            busy_until = now + move_seconds() + MOVE_SETTLE_S
                    print(f"{time.strftime('%H:%M:%S')} command: {name} {json.dumps({k: v for k, v in item.items() if k != 'command'})}",
                          file=sys.stderr, flush=True)
                    continue
                if name == "greet":
                    if manager is not None and last_command != "speak" and scan is None and not search.steps:
                        cues.greet(aim, time.monotonic(), why="wave")
                    continue
                if name == "palm":           # an open palm: stop looking about and hold still
                    cues.cancel()
                    search.steps = []
                    scan = None
                    if not spoken.aim_held(time.monotonic()):       # a hand in view does not undo Home's aim
                        spoken.hold_still(time.monotonic(), 10.0)
                    continue
                if name == "stop":
                    wobbler.stop()
                    if wobbling:
                        robot.client.send_command(SetWobblingCmd(enabled=False))
                        wobbling = False
                elif name == "speak":
                    wobbler.start()
                    if not wobbling:
                        robot.client.send_command(SetWobblingCmd(enabled=True))
                        wobbling = True
                elif command == "quit":
                    stopping.set()
                elif name == "turn_to":
                    now = time.monotonic()
                    yaw = command[1]
                    clear = len(command) > 2 and bool(command[2])      # Home's client heard a clear other speaker
                    lock = len(command) > 3 and bool(command[3])
                    scan = None               # a voice says where to look better than looking around does
                    current_yaw = humane_move.pose_yaw_pitch(robot.get_current_head_pose())[0]
                    change = yaw - current_yaw
                    stamp = time.strftime("%H:%M:%S")
                    reason = None
                    if manager is None:
                        reason = "no movement manager"
                    elif last_command == "speak":
                        reason = "speaking"
                    elif last_turn_at is not None and now - last_turn_at < TURN_GAP_S:
                        reason = "too soon"
                    elif spoken.holding(now) or spoken.aim_held(now):
                        reason = "holding still"
                    elif turn_under_way(change, now, turn_until, clear):
                        reason = "still turning"
                    elif abs(change) < TURN_MIN_DEG:
                        reason = "already there"
                    elif head_owner.refusal("voice clear" if clear else "voice", now, change):
                        reason = "holding a face"
                        mind_tap.event("think", "decision", "head refused", reason=reason)
                    if reason:
                        mind_tap.event("do", "move_skipped", reason, reason=reason)
                        if searching.is_set():
                            picture_after_turn(look_now, turned, 0.5, searching)
                        print(f"{stamp} turn: skipped ({reason}) head {current_yaw:.1f} -> {yaw:.1f} deg",
                              file=sys.stderr, flush=True)
                    else:
                        last_turn_at = now
                        if lock:
                            head_owner.release_lock()
                            head_owner.lock(yaw)
                        cues.cancel()
                        scan_wanted = scan_explicit = False
                        search.drop()
                        hold_was = hold.holding(now)      # a face in view keeps its own pitch
                        hold.clear()                # the head goes where the voice is: nothing is held until a face is found there
                        duration = max(0.6, abs(change) / 90)
                        aim = head_owner.move(robot, manager, yaw, aim[1] if hold_was else HOME_PITCH_DEG, duration, source="voice clear" if clear else "voice")    # no face: look up at where a seated adult's eyes are
                        busy_until = now + 2 * move_seconds() + MOVE_SETTLE_S
                        turn_until = busy_until
                        face_steer = FaceSteer(chasing=True)
                        if abs(change) >= TURN_PICTURE_DEG or searching.is_set():
                            searching.set()
                            picture_after_turn(look_now, turned, duration + 0.3, searching)
                        print(f"{stamp} turn: head {current_yaw:.1f} -> {yaw:.1f} deg", file=sys.stderr, flush=True)
                elif name == "show":
                    blocked = None
                    if manager is None:
                        blocked = "no movement manager"
                    elif scan is not None or search.steps or searching.is_set():
                        blocked = "looking around"
                    blocked = warm_block(command[1].get("kind"), blocked)
                    ears = robot.get_current_joint_positions()[1] if manager is not None else (0.0, 0.0)
                    said = show.start(cues, command[1], aim, time.monotonic(), antennas=ears, blocked=blocked)
                    print(f"{time.strftime('%H:%M:%S')} show: {said}", file=sys.stderr, flush=True)
                elif name == "cue":
                    if command[1] == "sound":
                        # Home asks for a search and then the glance for a bark (duplexSession "dog_barking"): the glance wins over
                        # a search still pending, or one that only just began. A seek already under way carries on.
                        if scan_wanted:
                            scan_wanted = scan_explicit = False
                            finish_voice_search(searching, look_now, turned)
                        if search.steps and (not search.explicit or time.monotonic() - search.started < SOUND_OVER_SEEK_S):
                            search.steps = []
                            search.running = False
                            finish_voice_search(searching, look_now, turned)
                    blocked = None
                    if manager is None:
                        blocked = "no movement manager"
                    elif last_command == "speak":
                        blocked = "speaking"
                    elif scan is not None:
                        blocked = "looking around"
                    elif search.steps or searching.is_set():
                        blocked = "searching"
                    blocked = warm_block(command[1], blocked)
                    if command[1] == "startle":
                        reason = cues.startle(aim, time.monotonic(), blocked)
                    elif command[1] in ("nod", "go_on"):
                        reason = cues.nod(aim, time.monotonic(), blocked)
                    elif command[1] == "perk":
                        reason = cues.greet(aim, time.monotonic(), blocked, why="perk")
                    else:
                        reason = cues.start(command[1], home_gestures.bearing_yaw_deg(command[2]), aim, time.monotonic(), blocked)
                    outcome = "started" if reason is None else f"skipped ({reason})"
                    if reason is not None:
                        mind_tap.event("do", "move_skipped", reason, reason=reason)
                    if command[1] in GESTURE_CUES:
                        outcome = "ran" if reason is None else f"held, {reason}"
                        print(f"{time.strftime('%H:%M:%S')} gesture: {command[1]} {outcome}", file=sys.stderr, flush=True)
                    else:
                        print(f"{time.strftime('%H:%M:%S')} cue: {command[1]} {outcome}", file=sys.stderr, flush=True)
                elif name == "look_up" and manager is not None and last_command != "speak":
                    # Tilt up only: keep facing the same way, or the head swings away from the person.
                    yaw = humane_move.pose_yaw_pitch(robot.get_current_head_pose())[0]
                    cues.cancel()
                    print(f"{time.strftime('%H:%M:%S')} look_up: tilting at {yaw:.1f} deg", file=sys.stderr, flush=True)
                    aim = head_owner.move(robot, manager, yaw, -20.0, 1.0, source="look up")
                    looked_up_at = time.monotonic()
                    busy_until = time.monotonic() + 2 * move_seconds() + MOVE_SETTLE_S
                    face_steer = FaceSteer()
                if name == "cue":
                    continue
                if name == "ponder":
                    # The turn clock (commons bot-host): Home is slow with its first words; a small tilt and back shows the robot is still thinking.
                    if manager is not None and last_command != "speak":
                        cues.greet(aim, time.monotonic(), why="ponder")
                    continue
                if name == "hearing":
                    note_presence()
                    keep_listening_pose()
                    note_speech()
                    continue
                if name not in ("look_up", "turn_to"):
                    apply_state(manager, name)
                if name == "thinking" and last_command != "thinking" and THINK_AWAY_DEG > 0:
                    think_at = time.monotonic() + THINK_AWAY_AFTER_S
                last_command = name
            if think_at is not None and last_command != "thinking":
                think_at = None               # the answer is here
            if (think_at is not None and manager is not None and time.monotonic() >= max(think_at, busy_until)):
                think_at = None
                import thermal_shed
                if (scan is None and not search.steps and not searching.is_set() and not spoken.busy()
                        and not spoken.holding(time.monotonic()) and _liveliness != "still" and not thermal_shed.SHED.idle_still):
                    cues.think(aim, time.monotonic(), THINK_AWAY_DEG, warm_block("think", None))
            if manager is not None:
                show.tick(cues, aim, time.monotonic(), "looking around" if scan is not None or search.steps else warm_block("dance", None))
                moved = run_due_cues(cues, head_owner, robot, manager, time.monotonic())
                if moved is not None:
                    aim = moved
                    if cues.announced:
                        hold.clear()
                        face_steer = FaceSteer(chasing=True)      # after the cue, settle on the face once
                busy_until = max(busy_until, cues.busy_until)  # no face steering while a cue is under way
                if looked_up_at is not None:
                    now = time.monotonic()
                    if hold.holding(now) or live_face() is not None or (last_face_seen or 0.0) > looked_up_at:
                        looked_up_at = None               # somebody is there: the face steering has the head from here
                    elif (now - looked_up_at >= LOOK_UP_RETURN_S and now >= busy_until and scan is None and not search.steps
                          and not spoken.busy() and not spoken.aim_held(now) and last_command != "speak"):
                        import handling_watch
                        if not handling_watch.blocked():
                            print(f"{time.strftime('%H:%M:%S')} look_up: nobody there, back to level", file=sys.stderr, flush=True)
                            here = humane_move.pose_yaw_pitch(robot.get_current_head_pose())[0]
                            aim = head_owner.move(robot, manager, here, HOME_PITCH_DEG, 1.0, source="look up")
                            busy_until = now + 2 * move_seconds() + MOVE_SETTLE_S
                            face_steer = FaceSteer()
                            looked_up_at = None
                import handling_watch
                import thermal_shed
                now, talking = time.monotonic(), last_command == "speak"
                occupied = (scan is not None or search.steps or searching.is_set() or spoken.busy() or handling_watch.blocked()
                            or now < busy_until)
                quiet = _liveliness == "still" or thermal_shed.SHED.idle_still or gaze_interest.is_set() or room_is_empty()
                glance = eye_contact is not None and eye_contact.glance_now(now, talking, hold.holding(now) or live_face() is not None)
                if glances is not None:       # these gaps replace the slow look-about schedule below
                    glance = glances.due(now * TIME_SCALE, talking) or glance
                if glance and not occupied and not quiet and cues.think(aim, now, THINK_AWAY_DEG or 8.0) is None:
                    busy_until = max(busy_until, cues.busy_until)
                if glances is None and idle_gaze_step(gaze, cues, hold, aim, now, occupied or talking,
                                                      interest_on=gaze_interest.is_set(), idle_still=thermal_shed.SHED.idle_still):
                    busy_until = max(busy_until, cues.busy_until)
            now = time.monotonic()
            head[0] = busy_until
            if (manager is not None and scan is None and not search.steps and not spoken.busy() and not spoken.aim_held(now)
                    and busy_until > 0.0):
                import handling_watch
                if not handling_watch.blocked():        # nothing to fall out of step with until the kit has moved the head once
                    try:
                        here = humane_move.pose_yaw_pitch(robot.get_current_head_pose())
                    except Exception as exc:
                        report("head pose while following another program", exc)
                        here = aim
                    was = outside.active
                    if outside.update(now, here[0], aim[0], busy_until):
                        if not was:
                            print(f"{time.strftime('%H:%M:%S')} move: outside, another program is moving the head "
                                  f"(now {here[0]:.1f}, the kit asked {aim[0]:.1f}); following it", file=sys.stderr, flush=True)
                        aim = head_owner.move(robot, manager, here[0], here[1], 0.4, source="outside")
                        hold.clear()
                        face_steer = FaceSteer()
                        recenter.activity(now)
            now = time.monotonic()
            if scan is not None and manager is not None and now >= scan_from and (now >= busy_until or scan.expired(now)):
                try:
                    if scan.looking:
                        frame = camera.get_frame() if camera is not None else None
                        if frame is not None:
                            found = faces_in(detector, frame)
                            here = humane_move.pose_yaw_pitch(robot.get_current_head_pose())
                            print(f"{time.strftime('%H:%M:%S')} {scan_log('wake', here[0], here[1], len(found))}", file=sys.stderr, flush=True)
                            scan.add(found, *here)
                        else:
                            print(f"{time.strftime('%H:%M:%S')} scan: wake no picture from the camera at this stop", file=sys.stderr, flush=True)
                    stop = scan.next_stop(now)
                    goal = (stop, SCAN_PITCH_DEG) if stop is not None else scan.target()
                    current = humane_move.pose_yaw_pitch(robot.get_current_head_pose())[0]
                    duration = max(0.4, abs(goal[0] - current) / SCAN_DEG_PER_S)
                    mind_tap.activity("searching", "head owner started wake scan")
                    aim = head_owner.move(robot, manager, goal[0], goal[1], duration, together=True, source="wake scan")
                    hold.clear()                    # looking around: what was held before says nothing now
                    busy_until = time.monotonic() + move_seconds() + SCAN_DWELL_S     # the head is there; the body follows
                    scan.looking = True
                    face_steer = FaceSteer(chasing=True)
                    scan_best = scan.best
                    if scan_best:
                        last_face_seen = time.monotonic()
                    if stop is None:
                        print(f"{time.strftime('%H:%M:%S')} wake look: {'settling on a face' if scan.best else 'saw nobody'} at {goal[0]:.0f}",
                              file=sys.stderr, flush=True)
                        scan = None
                        if not scan_best:
                            search.last = time.monotonic()      # nobody on waking: no voice scan for SEARCH_GAP_S
                        picture_after_turn(look_now, turned, duration + 0.3, searching)
                except Exception as exc:
                    report("look-around after waking", exc)
                    scan = None
                    searching.clear()
            if manager is not None and scan is None and not spoken.holding(now) and not spoken.busy() and (now >= busy_until or search.expired(now)) and now >= next_face_at:
                next_face_at = now + face_poll_s()
                face = live_face()
                if not smile_on.is_set():
                    smile_reflex = None       # off unloads the model
                elif smile_reflex is None and detector is not None:
                    import smile_reflex as smiles
                    smile_reflex = smiles.load(lambda: smile_events.put(True))
                if smile_reflex is not None and camera is not None:
                    import handling_watch
                    if smile_reader is None:
                        def observe_smile(crop):
                            # Read on the reader's thread: a read that turned off or failed mid-flight simply says nothing.
                            if smile_reflex is not None:
                                smile_reflex.observe(crop, enabled=smile_on.is_set(), held=handling_watch.blocked())

                        smile_reader = SmileReader(camera.get_frame, lambda frame: largest_face_crop(detector, frame),
                                                   observe_smile)
                    smile_reader.request()
                hold.see(face, now)
                if not follow_on.is_set():
                    look_runner = None
                elif detector is not None and camera is not None:
                    try:
                        import shared_look_runner
                        import handling_watch
                        if look_runner is None:
                            look_runner = shared_look_runner.SharedLookRunner(cues)
                        if look_reads is None:
                            # The faces are read beside this loop, never in it: one read took 0.59 s here (2026-12-22).
                            look_reads = shared_look_runner.FaceReads(camera.get_frame, detector.detect)
                            threading.Thread(target=look_reads.run, args=(stopping,), daemon=True).start()
                        if (look_runner.due(now) and not search.steps and not searching.is_set() and last_command != "speak"
                                and not handling_watch.blocked() and not shared_look_runner.quiet_now(follow["quiet"])):
                            look_reads.want(now)
                            read = look_reads.take(now)
                            if read is not None:
                                glance = look_runner.step(time.monotonic(), read[0], read[1], aim)
                                if glance is not None:
                                    print(shared_look_runner.followed_line(glance), file=sys.stderr, flush=True)
                                if glance is not None and follow["picture"]:
                                    # Once the head is there: the turn takes at least GLANCE_MIN_S, and the picture used to be taken in it.
                                    wait_s = max(home_gestures.GLANCE_MIN_S, abs(glance - aim[0]) / home_gestures.GLANCE_DEG_PER_S) + 0.3
                                    threading.Thread(target=send_shared_look, daemon=True,
                                                     args=(camera, base, cookie, stopping, glance, wait_s, robot)).start()
                    except ImportError as exc:
                        report("following a look", exc)
                        follow_on.clear()
                if scan_wanted:
                    scan_since = now if scan_since is None else scan_since
                    if face is not None or now - scan_since >= LOOK_CONFIRM_S:
                        scan_wanted = False
                        message = search.begin(humane_move.pose_yaw_pitch(robot.get_current_head_pose())[0], now, face, "spoken to", last_face_seen,
                                               scan_on=scan_enabled(), voice_yaw=voice_yaw, explicit=scan_explicit)
                        scan_explicit = False
                        if face is not None or not message:
                            finish_voice_search(searching, look_now, turned)
                        print(f"{time.strftime('%H:%M:%S')} {message or 'turn: not scanning (a face is in view, or one scan ran lately)'}"
                              f" faces={0 if face is None else 1} pitch={HOME_PITCH_DEG:.0f}", file=sys.stderr, flush=True)
                if face is not None:
                    note_presence()
                    recenter.activity(now)
                    last_face_seen = now
                    gaze.note_face(aim[0], now)
                import handling_watch
                if search.steps and handling_watch.blocked():
                    search.steps = []           # held or lying down: no sweep
                if search.steps or face is not None:
                    goal = search.next(face, now)
                    if face is not None and searching.is_set():
                        finish_voice_search(searching, look_now, turned)
                    if search.take_finished(now) and say_cant_see_enabled():
                        print(f"{time.strftime('%H:%M:%S')} turn: swept the whole range, no face; saying so", file=sys.stderr, flush=True)
                        threading.Thread(target=say_line, daemon=True, args=(
                            os.path.join(os.path.dirname(os.path.abspath(__file__)), "clips", CANT_SEE_CLIP),)).start()
                    if goal is not None:
                        duration = scan_move_duration(humane_move.pose_yaw_pitch(robot.get_current_head_pose())[0], goal[0])
                        aim = head_owner.move(robot, manager, goal[0], goal[1], duration, together=True, source="voice scan")    # head and body in one move
                        hold.clear()                # looking for the voice's owner: the old face is behind us
                        busy_until = now + move_seconds() + search.dwell()
                        face_steer = FaceSteer()
                        print(f"{time.strftime('%H:%M:%S')} {scan_log('voice', goal[0], goal[1], 0 if face is None else 1)}", file=sys.stderr, flush=True)
                        if not search.steps and searching.is_set():
                            picture_after_turn(look_now, turned, duration + 0.3, searching)
                        face = None
                step = face_steer.update(face)
                goal = follow_goal(aim, step, getattr(face, "ts", None), humane_move.pose_yaw_pitch(robot.get_current_head_pose()), face_lead) if step is not None else None
                if goal is not None:
                    duration = max(0.35, abs(step[0]) / 60)
                    mind_tap.activity("following face", "head owner follows a face")
                    mind_tap.event("think", "decision", "face lock-on", reason="face detected")
                    if not head_owner.locked:
                        head_owner.lock(goal[0])
                    aim = head_owner.move(robot, manager, goal[0], goal[1], duration, source="face lock")      # a face lock follows the person
                    if head_owner.locked:
                        head_owner.saw_face()
                    busy_until = now + (move_seconds() + MOVE_SETTLE_S if move_seconds() else 0.0)   # a glide never stops to settle
                if step is not None and move_seconds():
                    face_steer.moved()          # a queued move: pictures from before it say nothing. A glide needs no second look
            if manager is not None and not spoken.holding(now) and spoken.busy() and now >= busy_until and last_command != "speak":
                step = spoken.next(now)
                if step is not None:
                    aim = head_owner.move(robot, manager, step[0], step[1], step[2], source="spoken")    # capped again: 60 degrees, the speed ceiling
                    hold.clear()
                    busy_until = now + move_seconds() + MOVE_SETTLE_S
                    face_steer = FaceSteer()
            if manager is not None and pending_find is not None and not spoken.busy() and now >= busy_until and last_command != "speak":
                aim_id, clamped = pending_find
                joints = robot.get_current_joint_positions()
                pose_now = humane_move.pose_yaw_pitch(robot.get_current_head_pose())
                reached = Pose(pose_now[0], pose_now[1], math.degrees(joints[0][0]), True)
                find_requests.put((spoken.aim_seq, aim_id, clamped, reached))
                look_now.set()
                pending_find = None
                spoken.arrived(now)
            if manager is not None and smile_reflex is not None and not smile_events.empty():
                smile_events.get_nowait()
                import handling_watch
                if not handling_watch.blocked() and last_command != "speak":
                    cues.smile(aim, now)      # the small tilt and back a wave gets, each a different size; dropped while another cue runs
            if (manager is not None and scan is None and not search.steps and not searching.is_set() and not spoken.busy()
                    and not spoken.holding(now) and last_command != "speak" and now >= busy_until):
                goal = recenter.update(now, None, aim, False)
                if goal is not None:
                    mind_tap.activity("recentering", "head owner started recenter")
                    aim = head_owner.move(robot, manager, goal[0], goal[1], recenter_seconds(max(abs(aim[0]), abs(aim[1]))), source="recenter")    # a slow eased move toward the front, 60 degrees at most
                    hold.clear()
                    busy_until = now + 2 * move_seconds() + MOVE_SETTLE_S
                    face_steer = FaceSteer()
                    print(f"{time.strftime('%H:%M:%S')} turn: recentering, idle", file=sys.stderr, flush=True)
                    mind_tap.activity("idle", "head owner went idle")
            stopping.wait(LOOP_S)
    finally:
        mind_camera_stop.append(True)
        if mind_camera_thread is not None:
            mind_camera_thread.join(timeout=1)
        try:
            if manager is not None:
                manager.stop(reset_to_neutral=False)     # first, so the go-to-sleep move is not fought
        finally:
            try:
                if wobbler is not None:
                    wobbler.close()
                robot.client.send_command(SetWobblingCmd(enabled=False))
                try:
                    robot.stop_head_tracking()  # this helper started the finder; left on, it outlives the camera
                except Exception as exc:
                    report("face finder stop", exc)
            finally:
                if camera is not None:
                    camera.close()
                robot.client.disconnect()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
