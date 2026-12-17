"""Fallen or carried: read the IMU ten times a second, take the torque off when someone picks the robot up, and put it back.

Detection is shared with the rest of MaiPai (maipai_bot_host.presence.handling); this file only reads Pollen's daemon state,
drives that detector and acts on its report. KIT_HANDLING=0 turns the watch off.

The rule: while control_mode is "enabled" and the robot is held or lying down, the motors go to disabled so nothing strains.
Once we turned them off ourselves, the first reading with the motors already off puts them back on and plays the wake move.
Motors we did not disable are never enabled here.
"""
import dataclasses
import math
import os
import random
import threading
import time

STATE_PATH = ("/api/state/full?with_imu=true&with_head_pose=true&with_control_mode=true"
              "&with_target_head_pose=true&with_target_head_joints=true&with_target_body_yaw=true")
RATE_S = 0.1                # ten readings a second
FLAG = os.environ.get("KIT_HANDLING_FLAG", "/tmp/maipai-handled")   # exists while the robot is held or lying down
OWN_MOTION_RAD_S = 0.05     # the head turning faster than this against the body is the robot's own move, not a hand
OWN_MOTION_HOLD_S = 1.5     # and the sensor is not believed for this long after it
FEEL_ACCEL_M_S2 = 1.0       # while it moves itself, one reading this far from 1 g is more than a head move makes: maybe a hand
FEEL_S = 4.0                # it then starts no new move for this long, so the head stops and the sensor can be believed
FEEL_GAP_S = 8.0            # and waits this long after such a pause before the next one, so a shaky table cannot freeze it
GRAVITY_M_S2 = 9.81
CYCLE_WINDOW_S = 120.0      # more than MAX_CYCLES motor-off events inside this window means the detector is wrong...
MAX_CYCLES = 3
LATCH_S = 600.0             # ...so the watch leaves the motors alone for this long
CARRY_GAP_S = 30.0          # at most one carry line every 30 s, so a robot walked around is not chatty
CLIPS = {                   # pools of lines (spark/clips): each moment picks one at random, never the one it said last
    "carry": ("line_carry_1.wav", "line_carry_2.wav", "line_carry_3.wav"),
    "help": ("line_help_1.wav", "line_help_2.wav", "line_help_3.wav"),
}


def held():
    """True while the robot is held or lying down."""
    return os.path.exists(FLAG)


def feeling():
    """True while the watch holds the body still to tell a hand from its own move. The file ends by its age, so a crash cannot leave it up."""
    try:
        return time.time() - os.path.getmtime(FLAG + "-feel") < FEEL_S
    except OSError:
        return False


def blocked():
    """True while the body must not move (held, lying down, or holding still to feel for a hand): every code path that moves it checks this first."""
    return held() or feeling()


def _set_file(path, on):
    try:
        if on:
            open(path, "w").close()
        elif os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


def _set_flag(on):
    _set_file(FLAG, on)


class OwnMotion:
    """Tells the robot's own head moves from a hand: a head turning against the body, or a changing target, is its own.

    The daemon reports a target the whole time the motors are on, so a target that only sits there says nothing."""

    def __init__(self):
        self.rpy = None
        self.target = None
        self.t = 0.0
        self.until = 0.0
        self.mode = None

    def update(self, state, rpy, now):
        mode, was = state.get("control_mode"), self.mode
        self.mode = mode
        if mode == "disabled":       # motors off: the robot cannot move itself, only settle once as the head goes limp
            if was == "enabled":
                self.until = now + OWN_MOTION_HOLD_S
            self.rpy, self.target, self.t = None, None, now
            return now < self.until
        target = _target_angles(state)
        moving = False
        for new, old in ((rpy, self.rpy), (target, self.target)):
            if new and old and now > self.t and len(new) == len(old) and None not in new and None not in old:
                moving = moving or max(abs(a - b) for a, b in zip(new, old)) / (now - self.t) > OWN_MOTION_RAD_S
        self.rpy, self.target, self.t = rpy, target, now
        if moving:
            self.until = now + OWN_MOTION_HOLD_S
        return now < self.until


def _target_angles(state):
    """The commanded angles: head pose (or the joints when there is none) and the body. None where nothing is commanded."""
    pose = state.get("target_head_pose")
    head = [pose.get(key, 0.0) for key in ("roll", "pitch", "yaw")] if pose else list(state.get("target_head_joints") or [])
    body = state.get("target_body_yaw")
    return head + ([body] if body is not None else []) or None


def parse_state(state):
    """One daemon state sample as (head_rpy, imu). head_rpy is (roll, pitch, yaw) or None; imu renames temperature."""
    pose = state.get("head_pose") or {}
    rpy = tuple(pose.get(key) for key in ("roll", "pitch", "yaw")) if pose else None
    raw = state.get("imu")
    if not raw:
        return rpy, None
    imu = dict(raw)
    if "temperature" in imu:
        imu["temperature_c"] = imu.pop("temperature")
    return rpy, imu


class HandlingActions:
    """Turns the motors off and on around a hold, asks for help after a fall, and logs each change once."""

    def __init__(self, post, play, log, clips_dir="", pick=random.choice, clock=time.monotonic, busy=lambda: False):
        self.post = post            # post(path): one call to the daemon API
        self.play = play            # play(name): a cue sound from the kit's sounds directory
        self.log = log              # log(message): one line in the kit log
        self.clips_dir = clips_dir  # where the line clips are; play gets the full path
        self.pick = pick            # pick(list): which line to say, random by default
        self.clock = clock
        self.busy = busy            # busy(): True while Home or the chat app may be speaking; no line then, one voice at a time
        self._prev_on = True
        self._offs = []             # when the motors went off, for the cycle limit
        self._latched_until = 0.0
        self._last_line = {}        # pool -> the clip said last, so the next one differs
        self._carry_at = None       # when the last carry line was said
        self._was_holding = False
        self._carry_owed = False    # a carry line that could not be said because the speaker was taken
        self.handled = False        # True while the torque is off because we took it off
        self._said_failure = None   # one log line per distinct refusal, not one per reading
        self._seen = None           # (motion, posture) of the last report, so a change is logged once

    def apply(self, report, control_mode):
        """One report in: act on it, then log what changed."""
        motion = getattr(report, "motion", None)
        posture = getattr(report, "posture", None)
        now_on = bool(getattr(report, "motors_on", False))
        now = self.clock()
        if now < self._latched_until:
            return
        went_off = not now_on and self._prev_on
        self._prev_on = now_on
        if went_off:
            self._offs = [t for t in self._offs if now - t < CYCLE_WINDOW_S] + [now]
            if len(self._offs) > MAX_CYCLES:
                self._latched_until = now + LATCH_S
                self._offs = []
                _set_flag(False)
                self.log(f"handling: the motors went off {MAX_CYCLES + 1} times in {CYCLE_WINDOW_S:g} s, so the sensor is probably reading the robot's own moves. "
                         f"The watch leaves the motors alone for {LATCH_S / 60:g} minutes. Set KIT_HANDLING=0 in kit.env to turn it off.")
                return
        _set_flag(not now_on)
        if not now_on and control_mode == "enabled":
            self._call("/api/motors/set_mode/disabled", "turn the motors off")
            self.handled = True
        elif now_on and self.handled:
            # the motion gate may refuse (too soon after the last wake): stay "handled" and try again on the next reading
            if self._call("/api/motors/set_mode/enabled", "turn the motors back on") and self._call("/api/move/play/wake_up", "start the wake move"):
                self.handled = False
        if getattr(report, "ask_for_help", False):
            self.log(f"HELP: the robot fell over ({motion}, {posture}). Stand me up by hand, then check that nothing is catching.")
            self._say("help")
        holding = bool(getattr(report, "holding", False)) and not getattr(report, "fallen", False)
        if holding and not self._was_holding and (self._carry_at is None or self.clock() - self._carry_at >= CARRY_GAP_S):
            self._carry_owed = True
        if self._carry_owed and not holding:
            self._carry_owed = False        # put down before the speaker was free: nothing to say any more
        if self._carry_owed and self._say("carry"):
            self._carry_owed = False
            self._carry_at = self.clock()
        self._was_holding = holding
        seen = (motion, posture)
        if seen != self._seen:
            self._seen = seen
            self.log(f"handling: motion {motion}, posture {posture}")

    def _say(self, pool):
        """Say one line from the pool, different from the last one said from it. False when the speaker is taken."""
        choices = [c for c in CLIPS[pool] if c != self._last_line.get(pool)] or list(CLIPS[pool])
        if pool != "help" and self.busy():
            return False        # a help line is a safety line: the speaker owner (speaker.py) lets it past Home's turn
        clip = self.pick(choices)
        self._last_line[pool] = clip
        self.play(os.path.join(self.clips_dir, clip))
        return True

    def _call(self, path, what):
        try:
            self.post(path)
            return True
        except Exception as ex:
            if not self._said_failure == (path, str(ex)):
                self._said_failure = (path, str(ex))
                self.log(f"handling: could not {what}: {ex}. Turn the robot off if it is straining.")
            return False


def _without_gyro(reading):
    """The same reading with no rotation in it (the shared ImuReading is a pydantic model; a plain dataclass works too)."""
    still = {"gyroscope": (0.0, 0.0, 0.0)}
    return reading.model_copy(update=still) if hasattr(reading, "model_copy") else dataclasses.replace(reading, **still)


class Watch:
    """One daemon state sample in, one report acted on. It never stops reading while the robot moves itself.

    Its own head move spoils the gyroscope (the sensor is in the head), so during one only the size of the acceleration counts:
    a head move makes well under 1 m/s2 of it, a hand lifting the body makes more. One such reading starts a short pause in which
    no new move starts, the head comes to rest, and the full detector decides. A brisk lift is caught without the pause."""

    def __init__(self, monitor, actions, to_body, log=lambda message: None, own=None):
        self.monitor, self.actions, self.to_body, self.log = monitor, actions, to_body, log
        self.own = own or OwnMotion()
        self._rpy = None
        self._t = None
        self._feel_until = 0.0
        self._next_feel = 0.0

    def step(self, state, reading, rpy, now):
        own = self.own.update(state, rpy, now)
        if reading is not None and rpy is not None and None not in rpy:
            reading = self.to_body(reading, rpy, self._rpy, now - self._t if self._t is not None else 0.0)
            self._rpy, self._t = rpy, now
        else:
            self._rpy, self._t = None, None
        if own and reading is not None:
            off_gravity = abs(math.sqrt(sum(a * a for a in reading.accelerometer)) - GRAVITY_M_S2)
            if off_gravity > FEEL_ACCEL_M_S2 and now >= self._next_feel and not held():
                self._feel_until, self._next_feel = now + FEEL_S, now + FEEL_S + FEEL_GAP_S
                _set_file(FLAG + "-feel", True)
                self.log(f"handling: a jolt of {off_gravity:.1f} m/s2 while moving; holding still for {FEEL_S:g} s to feel for a hand")
            reading = _without_gyro(reading)
        if self._feel_until and now >= self._feel_until:
            self._feel_until = 0.0
            _set_file(FLAG + "-feel", False)
        report = self.monitor.update(reading, now)
        self.actions.apply(report, state.get("control_mode"))
        return report


def start(get_json, post, play, log, clips_dir="", busy=lambda: False):
    """Start the watch in a daemon thread and return its HandlingActions, or None when it is off or unusable."""
    if os.environ.get("KIT_HANDLING", "").strip() == "0":
        return None
    try:
        from maipai_bot_host.presence.handling import HandlingMonitor, ImuReading, to_body_frame
    except ImportError as ex:
        log(f"handling watch is off: {ex}. Run install.sh again, then restart run.sh.")
        return None

    _set_flag(False)
    _set_file(FLAG + "-feel", False)
    actions = HandlingActions(post=post, play=play, log=log, clips_dir=clips_dir, busy=busy)
    watch = Watch(HandlingMonitor(), actions, to_body_frame, log)
    stop = threading.Event()
    failed = False

    def loop():
        nonlocal failed
        while not stop.is_set():
            try:
                state = get_json(STATE_PATH)
                rpy, imu = parse_state(state)
                watch.step(state, ImuReading(**imu) if imu else None, rpy, time.monotonic())
                failed = False
            except Exception as ex:
                if not failed:
                    failed = True
                    log(f"handling watch error: {ex}. It keeps retrying every {RATE_S:g} s.")
            stop.wait(RATE_S)

    threading.Thread(target=loop, name="handling-watch", daemon=True).start()
    return actions