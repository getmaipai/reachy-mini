"""Fallen or carried: read the IMU ten times a second, take the torque off when someone picks the robot up, and put it back.

Detection is shared with the rest of MaiPai (maipai_bot_host.presence.handling); this file only reads Pollen's daemon state,
drives that detector and acts on its report. AGENT_HANDLING=0 turns the watch off.

The rule: while control_mode is "enabled" and the robot is held or lying down, the motors go to disabled so nothing strains.
Once we turned them off ourselves, the first reading with the motors already off puts them back on and plays the wake move.
Motors we did not disable are never enabled here.
"""
import dataclasses
import glob
import math
import os
import random
import threading
import time

STATE_PATH = ("/api/state/full?with_imu=true&with_head_pose=true&with_control_mode=true"
              "&with_target_head_pose=true&with_target_head_joints=true&with_target_body_yaw=true&with_doa=true")
RATE_S = 0.05               # twenty readings a second: the first sign of a lift needs three of them
# The daemon pushes the same state over a WebSocket (Pollen's documented way to read it continuously). 1,200 requests a minute
# wrote 1,400 journal lines a minute and filled the 200 MB journal in hours; the stream writes none.
STREAM_PATH = ("/api/state/ws/full?frequency=20&with_imu=true&with_head_pose=true&with_target_head_pose=true"
               "&with_target_head_joints=true&with_target_body_yaw=true&with_doa=true")
CONTROL_MODE_PATH = "/api/state/full?with_control_mode=true"      # the stream has no control mode: asked for once a second
CONTROL_MODE_S = 1.0
FALLBACK_RATE_S = 0.25      # while the stream is down, read by request this often
STREAM_RETRY_S = 5.0
FLAG = os.environ.get("AGENT_HANDLING_FLAG", "/tmp/maipai-handled")   # exists while the robot is held or lying down
OWN_MOTION_RAD_S = 0.05     # the head turning faster than this against the body is the robot's own move, not a hand
OWN_MOTION_HOLD_S = 1.5     # and the sensor is not believed for this long after it
SIGN_ACCEL_M_S2 = 1.0       # the first sign of a lift: the acceleration this far from 1 g, the same way each time...
SIGN_GYRO_RAD_S = 0.4       # ...or, with the head still, the body turning this fast...
SIGN_READINGS = 3           # ...on this many readings in a row (0.1 s). One bump or a shaking speaker never makes three one way
LOUD_FACTOR = 1.5           # while a sound plays the acceleration must be this much larger, and the gyroscope is not asked
WAKE_QUIET_S = 4.0          # a wake or sleep move throws the head up or down: no first sign for this long after one starts
FEEL_S = 4.0                # after a first sign nothing moves for this long, unless the full detector says held before then
GRAVITY_M_S2 = 9.81
CYCLE_WINDOW_S = 120.0      # more than MAX_CYCLES motor-off events inside this window means the detector is wrong...
MAX_CYCLES = 3
LATCH_S = 600.0             # ...so the watch leaves the motors alone for this long
CARRY_GAP_S = 30.0          # at most one carry line every 30 s, so a robot walked around is not chatty
HELD_FIRST_S = 8.0          # carried this long without being set down: one line about it
HELD_EVERY_S = 25.0         # ...then another every 25 s, at most three in one hold
HELD_MAX = 3
TIPPED_MIN_S = 2.0          # no tipped line in the first seconds of a lift, while the hand is still finding its grip
TIPPED_MAX = 2              # at most two tipped lines in one hold
TIPPED_GAP_S = 20.0         # ...and at least this apart
DOWN_MIN_S = 2.0            # a hold shorter than this ends quietly, with no put-down line
LINE_GAP_S = 6.0            # at least this between two held or tipped lines
DOWN_GAP_S = 3.0            # a put-down line may follow one after only this
HARD_READINGS = 5           # this many readings in a row tilted well off vertical is a hard move
TILT_COS = 0.64             # ...more than 50 degrees off vertical
JOLT_M_S2 = 4.0             # ...or this far from gravity in size
TURN_RAD_S = 2.5            # ...or the body turning this fast
CLIPS = {                   # pools of lines (agent/clips): each moment picks one at random, never the one it said last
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


_quiet_until = 0.0


def quiet(seconds, now=None):
    """No first sign for this long: the kit calls it when it starts a wake or sleep move, which lifts or drops the head hard."""
    global _quiet_until
    _quiet_until = (time.monotonic() if now is None else now) + seconds


class FirstSign:
    """The first sign of a hand, long before the 0.4 s the full detector takes: SIGN_READINGS readings in a row that a head move
    cannot make. While the robot moves itself only the acceleration counts, and it must pull the same way each time."""

    def __init__(self):
        self.n = 0
        self.side = 0

    def update(self, reading, own, loud=False):
        if reading is None:
            self.n, self.side = 0, 0
            return False
        scale = LOUD_FACTOR if loud else 1.0
        off = math.sqrt(sum(a * a for a in reading.accelerometer)) - GRAVITY_M_S2
        side = (off > 0) - (off < 0) if abs(off) > SIGN_ACCEL_M_S2 * scale else 0
        turning = not own and not loud and math.sqrt(sum(g * g for g in reading.gyroscope)) > SIGN_GYRO_RAD_S
        if side and self.side and side != self.side and not turning:
            self.n, self.side = 1, side          # it swung the other way: a shake, start counting again
        elif side or turning:
            self.n, self.side = self.n + 1, side or self.side
        else:
            self.n, self.side = 0, 0
        return self.n >= SIGN_READINGS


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

    def __init__(self, post, play, log, clips_dir="", pick=random.choice, clock=time.monotonic, busy=lambda: False, get=None, run=None,
                 home_dir="", live=None, speaking=lambda: False):
        self.post = post            # post(path): one call to the daemon API
        self.play = play            # play(name): a cue sound from the kit's sounds directory
        self.log = log              # log(message): one line in the kit log
        self.clips_dir = clips_dir  # where the line clips are; play gets the full path
        self.pick = pick            # pick(list): which line to say, random by default
        self.clock = clock
        self.get = get              # get(path): one read from the daemon API, for the moves it is playing
        self.run = run or (lambda fn: threading.Thread(target=fn, name="handling-stop", daemon=True).start())
        self.busy = busy            # busy(): True while Home or the chat app may be speaking; no line then, one voice at a time
        self.home_dir = home_dir    # where Home's recorded move lines live; they change whenever a set is synced in
        self.live = live            # live(event): a path Home recorded for this moment, or None when it has none
        self.speaking = speaking    # speaking(): True while some other voice owns the speaker right now
        self._prev_on = True
        self._offs = []             # when the motors went off, for the cycle limit
        self._latched_until = 0.0
        self._last_line = {}        # pool -> the clip said last, so the next one differs
        self._said = {}             # pool -> what has been said from it, so nothing repeats until the pool is done
        self._carry_at = None       # when the last carry line was said
        self._was_holding = False
        self._carry_owed = False    # a carry line that could not be said because the speaker was taken
        self._hold_since = None     # when the hold now running began
        self._held_count = 0        # held lines said in this hold
        self._tipped_count = 0      # tipped lines said in this hold
        self._next_held_at = None   # when the next held line may be said
        self._held_at = self._tipped_at = self._down_at = None      # when each of them was last said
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
                         f"The watch leaves the motors alone for {LATCH_S / 60:g} minutes. Set AGENT_HANDLING=0 in agent.env to turn it off.")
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
        was = self._was_holding
        self._was_holding = holding
        if holding and not was:
            self._hold_since = now
            self._held_count = self._tipped_count = 0
            self._next_held_at = now + HELD_FIRST_S
            if self._carry_at is None or now - self._carry_at >= CARRY_GAP_S:
                self._carry_owed = True
        if self._carry_owed and not holding:
            self._carry_owed = False        # put down before the speaker was free: nothing to say any more
        if self._carry_owed and self._say("carry"):
            self._carry_owed = False
            self._carry_at = self.clock()
        if holding and was:
            self._maybe_held(now)
        elif not holding and was and not getattr(report, "fallen", False):
            self._maybe_down(now)
        seen = (motion, posture)
        if seen != self._seen:
            self._seen = seen
            self.log(f"handling: motion {motion}, posture {posture}")

    def first_sign(self):
        """A hand, most likely: cancel what the daemon is playing and say the carry line now. The motors stay on, so the head is held
        where it is and not dropped; the full detector takes them off if it is a lift."""
        self.run(self._stop_moves)
        now = self.clock()
        if (self._carry_at is None or now - self._carry_at >= CARRY_GAP_S) and self._say("carry"):
            self._carry_at = now

    def tipped(self):
        """The robot was moved hard while it was in a hand: one line about it, twice at most per hold."""
        now = self.clock()
        if not self._was_holding or self._tipped_count >= TIPPED_MAX:
            return
        if self.busy():
            return                      # like the carry line: it waits for the speaker, but not for another voice to end
        if self._hold_since is not None and now - self._hold_since < TIPPED_MIN_S:
            return
        if self._tipped_at is not None and now - self._tipped_at < TIPPED_GAP_S:
            return
        recent = self._recent_line_at()
        if recent is not None and now - recent < LINE_GAP_S:
            return
        self._tipped_count += 1
        self._tipped_at = now
        self.run(lambda: self._event_line("tipped", "tipped"))

    def _recent_line_at(self):
        """When the newest of the held, tipped and down lines was said, so their spacing can be checked."""
        times = [t for t in (self._held_at, self._tipped_at, self._down_at) if t is not None]
        return max(times) if times else None

    def _maybe_held(self, now):
        """Still being carried: one line after HELD_FIRST_S and then every HELD_EVERY_S, three at most in one hold."""
        if self._held_count >= HELD_MAX or now < self._next_held_at:
            return
        recent = self._recent_line_at()
        if recent is not None and now - recent < LINE_GAP_S:
            return
        if self.speaking():
            return
        self._held_count += 1
        self._held_at = now
        self._next_held_at = now + HELD_EVERY_S
        self.run(lambda: self._event_line("held", "held", still=lambda: self._was_holding))

    def _maybe_down(self, now):
        """Put down: one line about it, unless the hold was too short to be worth mentioning."""
        if self._hold_since is not None and now - self._hold_since < DOWN_MIN_S:
            return
        if self._down_at is not None and now - self._down_at < DOWN_GAP_S:
            return
        if self.speaking():
            return
        self._down_at = now
        self.run(lambda: self._event_line("down", "down", still=lambda: not self._was_holding))

    def _choices(self, pool):
        """Every line that may be said for one event: the stored ones, read from the folder every time because a sync swaps them,
        plus the bundled carry set."""
        found = sorted(glob.glob(os.path.join(self.home_dir, f"move-{pool}-*.wav"))) if self.home_dir else []
        return found + [os.path.join(self.clips_dir, clip) for clip in CLIPS.get(pool, ())]

    def _rotate(self, pool, choices):
        """One of choices, never repeating one until the whole set has been said."""
        done = [c for c in self._said.get(pool, []) if c in choices]
        fresh = [c for c in choices if c not in done] or list(choices)
        choice = self.pick(fresh)
        done.append(choice)
        self._said[pool] = done
        return choice

    def _event_line(self, pool, event, still=None):
        """Say one line for an event: Home's recording when it answers, else the stored one, else nothing at all."""
        if still is not None and not still():
            return None
        path = None
        if self.live:
            try:
                path = self.live(event) or None
            except Exception:
                path = None
        if path is None:
            choices = self._choices(pool)
            path = self._rotate(pool, choices) if choices else None
        if path is None:
            return None
        self.play(path)
        return path

    def _stop_moves(self):
        if self.get is None:
            return
        try:
            for move in self.get("/api/move/running") or []:
                self.post("/api/move/stop", {"uuid": move["uuid"]})
        except Exception as ex:
            if not self._said_failure == ("stop", str(ex)):
                self._said_failure = ("stop", str(ex))
                self.log(f"handling: could not stop the running move: {ex}. New moves are still refused while it is held.")

    def _say(self, pool):
        """Say one line from the pool, at once. False when the speaker is taken or the pool holds nothing."""
        if pool != "help" and self.busy():
            return False        # a help line is a safety line: the speaker owner (speaker.py) lets it past Home's turn
        choices = self._choices(pool)
        if not choices:
            return False
        if pool == "help":      # the help rule: never the one said last
            clip = self.pick([c for c in choices if c != self._last_line.get(pool)] or list(choices))
            self._last_line[pool] = clip
        else:
            clip = self._rotate(pool, choices)
        self.play(clip)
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
    a head move makes well under 1 m/s2 of it, a hand lifting the body makes more. The first sign of a hand (FirstSign) acts at once:
    nothing new moves, what is moving is held where it is, and the carry line is said. The full detector then decides about the motors."""

    def __init__(self, monitor, actions, to_body, log=lambda message: None, own=None, loud=lambda: False):
        self.monitor, self.actions, self.to_body, self.log, self.loud = monitor, actions, to_body, log, loud
        self.own = own or OwnMotion()
        self.first = FirstSign()
        self.hard = HardMove()
        self._rpy = None
        self._t = None
        self._mode = None
        self._feel_until = 0.0
        self._signed = False
        self.poll_s = 0.0           # how long the last read of the daemon took, for the latency in the log

    def step(self, state, reading, rpy, now):
        own = self.own.update(state, rpy, now)
        mode, was = state.get("control_mode"), self._mode
        self._mode = mode
        if mode == "enabled" and was == "disabled":
            quiet(WAKE_QUIET_S, now)             # the motors came on: a wake move follows
        if reading is not None and rpy is not None and None not in rpy:
            reading = self.to_body(reading, rpy, self._rpy, now - self._t if self._t is not None else 0.0)
            self._rpy, self._t = rpy, now
        else:
            self._rpy, self._t = None, None
        sign = self.first.update(None if now < _quiet_until else reading, own, self.loud())
        if sign and not held():
            self._feel_until = now + FEEL_S
            _set_file(FLAG + "-feel", True)      # read by every mover, in this process and the body helper's
            if not self._signed:
                self._signed = True
                self.log(f"handling: first sign of a lift after {SIGN_READINGS} readings {RATE_S * 1000:g} ms apart (the last read took "
                         f"{self.poll_s * 1000:.0f} ms); holding still for {FEEL_S:g} s")
                self.actions.first_sign()
        elif not sign:
            self._signed = False
        if own and now < _quiet_until:
            return None                          # a wake or sleep move: as before, nothing read during it reaches the detector
        if own and reading is not None:
            reading = _without_gyro(reading)
        if self._feel_until and now >= self._feel_until:
            self._feel_until = 0.0
            _set_file(FLAG + "-feel", False)
        report = self.monitor.update(reading, now)
        self.actions.apply(report, state.get("control_mode"))
        if self.hard.update(reading) and held():
            self.actions.tipped()
        return report


class HardMove:
    """The robot was moved hard: five readings in a row tilted well off vertical, a jolt away from gravity, or a fast turn."""

    def __init__(self):
        self.count = 0

    def update(self, reading):
        if reading is None:
            self.count = 0
            return False
        accel = tuple(reading.accelerometer)
        size = math.sqrt(sum(a * a for a in accel))
        hard = ((size and accel[2] / size < TILT_COS) or abs(size - GRAVITY_M_S2) > JOLT_M_S2
                or math.sqrt(sum(g * g for g in reading.gyroscope)) > TURN_RAD_S)
        self.count = self.count + 1 if hard else 0
        return self.count >= HARD_READINGS


def start(get_json, post, play, log, clips_dir="", busy=lambda: False, loud=lambda: False, home_dir="", live=None,
          speaking=lambda: False, on_state=None, stream_url=None):
    """Start the watch in a daemon thread and return its HandlingActions, or None when it is off or unusable."""
    if os.environ.get("AGENT_HANDLING", "").strip() == "0":
        return None
    try:
        from maipai_bot_host.presence.handling import HandlingMonitor, ImuReading, to_body_frame
    except ImportError as ex:
        log(f"handling watch is off: {ex}. Run install.sh again, then restart run.sh.")
        return None

    _set_flag(False)
    _set_file(FLAG + "-feel", False)
    actions = HandlingActions(post=post, play=play, log=log, clips_dir=clips_dir, busy=busy, get=get_json, home_dir=home_dir,
                              live=live, speaking=speaking)
    watch = Watch(HandlingMonitor(), actions, to_body_frame, log, loud=loud)
    stop = threading.Event()
    failed = False
    streaming, said_closed = False, [False]
    if stream_url is None and os.environ.get("AGENT_STATE_STREAM", "").strip() != "0":
        stream_url = os.environ.get("AGENT_API", "http://127.0.0.1:8000").replace("http", "ws", 1) + STREAM_PATH

    def use(state, took):
        """One reading, from the stream or from a request: the same steps either way."""
        nonlocal failed
        try:
            if on_state is not None:
                on_state(time.monotonic(), state)       # the same reading serves the wake bearing: no second poll
            rpy, imu = parse_state(state)
            watch.poll_s = took
            watch.step(state, ImuReading(**imu) if imu else None, rpy, time.monotonic())
            failed = False
        except Exception as ex:
            if not failed:
                failed = True
                log(f"handling watch error: {ex}. It keeps retrying.")

    def stream():
        """Read frames from the daemon's state stream until it closes; returns why it ended. The stream carries no control
        mode, so that is asked for once a second and put into each frame."""
        import json
        from websockets.sync.client import connect
        mode, mode_at = None, 0.0
        with connect(stream_url, open_timeout=3, max_size=None) as socket:
            nonlocal streaming
            while not stop.is_set():
                try:
                    frame = socket.recv(timeout=1.0)
                except TimeoutError:
                    return "no frame for 1 s"
                now = time.monotonic()
                if mode is None or now - mode_at >= CONTROL_MODE_S:
                    mode_at = now
                    try:
                        mode = get_json(CONTROL_MODE_PATH).get("control_mode", mode)
                    except Exception:
                        pass                                # keep the last one: a missed read is not a changed mode
                state = json.loads(frame)
                state["control_mode"] = mode
                if not streaming:
                    streaming = True
                    if said_closed[0]:
                        log("handling watch: the daemon's state stream is back.")
                    said_closed[0] = False
                use(state, 0.0)
        return "stopped"

    def loop():
        nonlocal failed, streaming
        retry_at = 0.0
        while not stop.is_set():
            if stream_url and time.monotonic() >= retry_at:
                try:
                    reason = stream()
                except Exception as ex:
                    reason = f"{type(ex).__name__}: {ex}"
                streaming = False
                retry_at = time.monotonic() + STREAM_RETRY_S
                if stop.is_set():
                    return
                if not said_closed[0]:
                    said_closed[0] = True
                    log(f"handling watch: the daemon's state stream closed ({reason}). Reading by request until it is back.")
            began = time.monotonic()
            try:
                state = get_json(STATE_PATH)
            except Exception as ex:
                state = None
                if not failed:
                    failed = True
                    log(f"handling watch error: {ex}. It keeps retrying every {FALLBACK_RATE_S:g} s.")
            if state is not None:
                use(state, time.monotonic() - began)
            stop.wait(max(0.0, (FALLBACK_RATE_S if stream_url else RATE_S) - (time.monotonic() - began)))

    threading.Thread(target=loop, name="handling-watch", daemon=True).start()
    return actions