"""Fallen or carried: read the IMU ten times a second, take the torque off when someone picks the robot up, and put it back.

Detection is shared with the rest of MaiPai (maipai_bot_host.presence.handling); this file only reads Pollen's daemon state,
drives that detector and acts on its report. AGENT_HANDLING=0 turns the watch off.

The rule: while control_mode is "enabled" and the robot is held or lying down, the motors go to disabled so nothing strains.
Once we turned them off ourselves, the first reading with the motors already off puts them back on and plays the wake move.
Motors we did not disable are never enabled here.
"""
import glob
import os
import random
import threading
import time

import daemon_link
import motion_gate

# FirstSign and its thresholds are shared by every bot: maipai_bot_host.presence.first_sign.
from maipai_bot_host.presence.first_sign import (  # noqa: E402, F401  (the watch and its tests read these here)
    GRAVITY_M_S2,
    LOUD_FACTOR,
    SIGN_ACCEL_M_S2,
    SIGN_GYRO_RAD_S,
    SIGN_READINGS,
    FirstSign,
)
# What the body does about a hand (motors rest, lines, own move, hard move) is shared too: presence.handling_reaction.
from maipai_bot_host import mind_tap
from maipai_bot_host.presence import handling_reaction as _shared  # noqa: E402
from maipai_bot_host.presence.handling_reaction import (  # noqa: E402, F401  (the watch and its tests read these here)
    HARD_READINGS,
    JOLT_M_S2,
    TILT_COS,
    TURN_RAD_S,
    HardMove,
)

STATE_PATH = ("/api/state/full?with_imu=true&with_head_pose=true&with_control_mode=true"
              "&with_target_head_pose=true&with_target_head_joints=true&with_target_body_yaw=true&with_doa=true")
RATE_S = 0.05               # twenty readings a second: the first sign of a lift needs three of them
ASLEEP_RATE_S = 0.2         # asleep, five readings a second are enough: three of them still catch a lift within a second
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
WAKE_QUIET_S = 4.0          # a wake or sleep move throws the head up or down: no first sign for this long after one starts
FEEL_S = 4.0                # after a first sign nothing moves for this long, unless the full detector says held before then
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


def _motors(state):
    """True while the daemon says the motors are on, False while off, None when it does not say."""
    return {"enabled": True, "disabled": False}.get(state.get("control_mode"))


class OwnMotion(_shared.OwnMotion):
    """Tells the robot's own head moves from a hand (shared: maipai_bot_host.presence.handling_reaction.OwnMotion).

    The seam: Pollen's daemon state gives the motor mode and the head and body targets."""

    def __init__(self):
        super().__init__(OWN_MOTION_RAD_S, OWN_MOTION_HOLD_S)

    def update(self, state, rpy, now):
        return super().update(_motors(state), rpy, _target_angles(state), now)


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


class HandlingActions(_shared.HandlingReaction):
    """Turns the motors off and on around a hold, asks for help after a fall, and says the lines.

    The rule is shared by every bot (maipai_bot_host.presence.handling_reaction.HandlingReaction). This is the robot's seam:
    Pollen's daemon calls, the flag file every mover reads, and where the lines are."""

    def __init__(self, post, play, log, clips_dir="", pick=random.choice, clock=time.monotonic, busy=lambda: False, get=None, run=None,
                 home_dir="", live=None, speaking=lambda: False):
        self.post = post            # post(path): one call to the daemon API
        self.get = get              # get(path): one read from the daemon API, for the moves it is playing
        self.clips_dir = clips_dir  # where the bundled line clips are; play gets the full path
        self.home_dir = home_dir    # where Home's recorded move lines live; they change whenever a set is synced in
        super().__init__(
            motors_off=lambda: self.post("/api/motors/set_mode/disabled"),
            motors_on=self._wake_motors,
            wake=lambda: self.post(motion_gate.WAKE_UP),
            stop_moves=self._stop_running if get is not None else None,
            set_held=lambda on: _set_flag(on),
            choices=self._lines, play=play, log=log, live=live, busy=busy, speaking=speaking, pick=pick, clock=clock,
            run=run or (lambda fn: threading.Thread(target=fn, name="handling-stop", daemon=True).start()),
            timings=_shared.Timings(
                cycle_window_s=CYCLE_WINDOW_S, max_cycles=MAX_CYCLES, latch_s=LATCH_S, carry_gap_s=CARRY_GAP_S,
                held_first_s=HELD_FIRST_S, held_every_s=HELD_EVERY_S, held_max=HELD_MAX, tipped_min_s=TIPPED_MIN_S,
                tipped_max=TIPPED_MAX, tipped_gap_s=TIPPED_GAP_S, down_min_s=DOWN_MIN_S, line_gap_s=LINE_GAP_S,
                down_gap_s=DOWN_GAP_S),
            off_hint="Set AGENT_HANDLING=0 in agent.env to turn it off.")

    def _wake_motors(self):
        """The kit's one wake helper, with no retry of its own: a refusal is raised, and the shared rule tries again on the next reading."""
        refused = []
        if not motion_gate.wake(self.post, None, say=refused.append, tries=0):
            raise motion_gate.MoveRefused(refused[0])

    def apply(self, report, control_mode):
        """control_mode is the daemon's word ("enabled") from the kit, or True from the shared watch."""
        summary = "handling clear" if getattr(report, "motors_on", False) else "held or tilted"
        if summary != getattr(self, "_mind_handling", None):    # a report arrives on every reading; the view wants changes
            self._mind_handling = summary
            mind_tap.event("sense", "handling", summary, reason="daemon state changed")
        super().apply(report, control_mode is True or control_mode == "enabled")

    def _lines(self, pool):
        """Every line that may be said for one event: the stored ones, read from the folder every time because a sync swaps them,
        plus the bundled carry set."""
        found = sorted(glob.glob(os.path.join(self.home_dir, f"move-{pool}-*.wav"))) if self.home_dir else []
        return found + [os.path.join(self.clips_dir, clip) for clip in CLIPS.get(pool, ())]

    def _stop_running(self):
        for move in self.get("/api/move/running") or []:
            self.post("/api/move/stop", {"uuid": move["uuid"]})


class Watch(_shared.HandlingWatch):
    """One daemon state sample in, one report acted on (shared: maipai_bot_host.presence.handling_reaction.HandlingWatch).

    The seam: the daemon's state gives the motor mode, and the flag files tell this process and the body helper's to hold still."""

    def __init__(self, monitor, actions, to_body, log=lambda message: None, own=None, loud=lambda: False):
        super().__init__(monitor, actions, to_body, held=lambda: held(), set_feel=lambda on: _set_file(FLAG + "-feel", on),
                         quiet_until=lambda: _quiet_until, quiet=lambda seconds, now: quiet(seconds, now), log=log, loud=loud,
                         feel_s=FEEL_S, wake_quiet_s=WAKE_QUIET_S, rate_s=RATE_S)
        self.own = own or OwnMotion()
        self.rest_axis = None       # AGENT_LEARNED_UP=1: which way is up as this robot sits, learned while still
        if os.environ.get("AGENT_LEARNED_UP", "").strip() == "1":
            from maipai_bot_host.presence.rest_axis import RestAxis
            self.rest_axis = RestAxis()

    def step(self, state, reading, rpy, now):
        own = self.own.update(state, rpy, now)
        if self.rest_axis is not None:
            self._learned_lift(reading, rpy, now, own)
        return self.observe(reading, rpy, now, own=own, motors=_motors(state))

    def _learned_lift(self, reading, rpy, now, own):
        """A pull away from the learned rest holds the body still, like a first sign. It never turns a motor off or on."""
        if reading is None or rpy is None or None in rpy:
            return
        lifting = self.rest_axis.observe(self.to_body(reading, rpy), now).lifting
        if lifting and not own and not self._held() and now >= self._quiet_until():
            self._feel_until = now + self.feel_s      # the shared watch clears the flag when this runs out
            self._set_feel(True)


def start(get_json, post, play, log, clips_dir="", busy=lambda: False, loud=lambda: False, home_dir="", live=None,
          speaking=lambda: False, on_state=None, stream_url=None, sleeping=lambda: False):
    """Start the watch in a daemon thread and return its HandlingActions, or None when it is off or unusable.

    The actions carry a stop() handle: calling it ends the watch thread and no reading arrives after that."""
    # A flag left behind by a crashed run would freeze every move, so both flags are cleared before anything else decides what to do.
    _set_flag(False)
    _set_file(FLAG + "-feel", False)
    if os.environ.get("AGENT_HANDLING", "").strip() == "0":
        return None
    try:
        from maipai_bot_host.presence.handling import HandlingMonitor, ImuReading, to_body_frame
    except ImportError as ex:
        log(f"handling watch is off: {ex}. Run install.sh again, then restart run.sh.")
        return None

    actions = HandlingActions(post=post, play=play, log=log, clips_dir=clips_dir, busy=busy, get=get_json, home_dir=home_dir,
                              live=live, speaking=speaking)
    watch = Watch(HandlingMonitor(), actions, to_body_frame, log, loud=loud)
    halt = threading.Event()
    failed = False
    streaming, said_closed = False, [False]
    if stream_url is None and os.environ.get("AGENT_STATE_STREAM", "").strip() != "0":
        stream_url = daemon_link.url().replace("http", "ws", 1) + STREAM_PATH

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
        mode, mode_at, last_use = None, 0.0, 0.0
        with connect(stream_url, open_timeout=3, max_size=None) as socket:
            nonlocal streaming
            while not halt.is_set():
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
                if sleeping() and now - last_use < ASLEEP_RATE_S:
                    continue                                # asleep: five readings a second, the rest of the frames are dropped
                last_use = now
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
        while not halt.is_set():
            if stream_url and time.monotonic() >= retry_at:
                try:
                    reason = stream()
                except Exception as ex:
                    reason = f"{type(ex).__name__}: {ex}"
                streaming = False
                retry_at = time.monotonic() + STREAM_RETRY_S
                if halt.is_set():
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
            rate = FALLBACK_RATE_S if stream_url else (ASLEEP_RATE_S if sleeping() else RATE_S)
            halt.wait(max(0.0, rate - (time.monotonic() - began)))

    def stop():
        """End the watch: the loop leaves at once and the state stream closes with it."""
        halt.set()

    threading.Thread(target=loop, name="handling-watch", daemon=True).start()
    actions.stop = stop
    return actions