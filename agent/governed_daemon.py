"""The one place every Reachy motor command passes, inside Pollen's daemon. governor.sh installs it.

Pollen's apps, gotos, recorded moves, wake and sleep moves and speech wobble all end in the motor writes of RobotBackend. Those
writes go through the shared motion governor (maipai_bot_host.motion_governor) here, so nothing moves faster than the limits,
whoever asked. The limits are set in this file and nowhere else: one maximum for every motor, the head's turning speed, and
the named exceptions (none today). The governor's standing conditions slow or hold every motor for a reason the robot can sense:
low_battery from the power reading below, held from the handling watch's flag. A write the governor cannot limit is refused.
"""
import asyncio
import json
import logging
import os
import struct
import math
import time

import numpy as np

from maipai_bot_host.motion_governor import Actuator, Coupled, MotionGovernor

MAX_DEG_PER_S = 120.0           # every motor, antennas included, and the head as a whole (owner, 2026-12-20: whatever reads as natural)
ACCEL_DEG_S2 = 700.0
MAX_STEP_S = 0.03               # the motor loop ticks every 0.02 s; a later tick moves no further than this much time allows
STALE_S = 0.5                   # no write for this long: the last position may be wrong, start again from the measured one
SETTLE_POLLS = 400              # of 20 ms: how long a Pollen goto waits for the motors to arrive
LOG_EVERY_S = 5.0
MEASURE_S = 0.06                # the measured speed in the log is an average over at least this long

HEAD = ("body_yaw",) + tuple(f"stewart_{n}" for n in range(1, 7))
ACTUATORS = tuple(Actuator(name, group="head") for name in HEAD) + (Actuator("right_antenna"), Actuator("left_antenna"))
# A per-motor override goes in ACTUATORS above. A temporary exception is a Profile here, with when it applies and how long it
# may last. Nothing turns one on today: there is no sensor that could tell the robot it is, say, riding in a car.
PROFILES = ()

# What the daemon may ask of the controller besides positions: reading, torque and modes. Nothing here moves a motor to a place.
ALLOWED = frozenset({
    "async_read_raw_bytes", "async_write_pid_gains", "close", "disable_torque", "disable_torque_on_ids", "enable_antennas",
    "enable_body_rotation", "enable_stewart_platform", "enable_torque", "enable_torque_on_ids", "is_torque_enabled",
    "set_antennas_operating_mode", "set_stewart_platform_operating_mode", "set_body_rotation_operating_mode",
    "set_antennas_goal_current", "set_stewart_platform_goal_current", "set_body_rotation_goal_current",
    "get_stats", "get_motor_name_id", "get_last_position", "get_stewart_platform_operating_mode",
})
NEEDED = ("_update", "enable_motors", "disable_motors", "set_motor_torque_ids", "set_head_operation_mode",
          "set_antennas_operation_mode", "goto_target")

log = logging.getLogger("maipai.governor")

# Power. The robot has no battery gauge. Every motor reports the voltage it is fed (register 144, tenths of a volt), which is read here
# every POWER_EVERY_S whatever the robot is doing and left in POWER_FILE for the agent. Measured 2026-12-20, asleep: plugged in 7.3 V,
# unplugged 6.6 V. The thresholds below are starting values, not a calibration: a log across one full discharge sets them. No percentage
# is given because none has been measured.
POWER_EVERY_S = 10.0
POWER_LOG_S = 60.0
POWER_FILE = "/tmp/maipai-power.json"
POWER_HISTORY = os.path.expanduser("~/maipai-agent/power-history.csv")   # one row a minute, kept across restarts: a discharge curve
POWER_REGISTER, POWER_BYTES = 144, 2
PLUGGED_V, UNPLUGGED_V = 7.0, 6.8       # plugged in from 7.0 up; battery once it falls under 6.8
LOW_V, LOW_CLEAR_V = 6.3, 6.5           # 3.15 V a cell on a two-cell pack; clears from 6.5 up

# Standing conditions (maipai_bot_host.motion_governor.CONDITIONS, the names every MaiPai bot uses). Each is looked at every
# CONDITION_EVERY_S and set or cleared on the governor, with one log line per change. low_battery (half speed) follows PowerWatch's
# "low". held (no movement) follows the file the agent's handling watch keeps while the robot is held or lying down; the agent
# removes it before it turns the motors back on and at its own start, so the wake move is not held back.
CONDITION_EVERY_S = 0.2
HANDLED_FLAG = os.environ.get("AGENT_HANDLING_FLAG", "/tmp/maipai-handled")     # the same file as agent/handling_watch.py FLAG


def _uptime():
    with open("/proc/uptime") as f:
        return float(f.read().split()[0])


class PowerWatch:
    """Reads the motors' input voltage and says plugged, battery or low. Never raises: a failed read must not stop the motor loop."""

    def __init__(self, controller, clock=time.monotonic, wall=time.time, path=POWER_FILE, history=None, uptime=None):
        self._c, self._clock, self._wall, self._path = controller, clock, wall, path
        self._history, self._uptime = history, uptime or _uptime
        self._row_at = -math.inf
        self._due = -math.inf
        self._logged_at = -math.inf
        self._failed_at = -math.inf
        self.state = None

    def tick(self):
        now = self._clock()
        if now < self._due:
            return
        self._due = now + POWER_EVERY_S
        try:
            volts, low, high = self._read()
        except Exception as ex:                     # a read during a torque change, a closed port: try again at the next time
            if now - self._failed_at >= POWER_LOG_S:
                self._failed_at = now
                log.warning("could not read the motor voltage: %s", ex)
            return
        before, self.state = self.state, self._classify(volts)
        self._save(volts)
        if now - self._row_at >= POWER_LOG_S:
            self._row_at = now
            self._keep(volts, low, high)
        if self.state != before or now - self._logged_at >= POWER_LOG_S:
            self._logged_at = now
            log.info("power: %.1f V, %s", volts, {"plugged": "plugged in", "battery": "on battery", "low": "low battery"}[self.state])

    def _read(self):
        ids = sorted(self._c.get_motor_name_id().values())
        chosen = sorted({ids[0], ids[len(ids) // 2], ids[-1]})
        values = sorted(struct.unpack("<h", bytes(self._c.async_read_raw_bytes(i, POWER_REGISTER, POWER_BYTES)))[0] / 10.0 for i in chosen)
        return values[len(values) // 2], values[0], values[-1]       # the middle one decides: a single bad answer does not

    def _classify(self, volts):
        if self.state == "low":
            return "low" if volts < LOW_CLEAR_V else "battery"
        if volts < LOW_V:
            return "low"
        if self.state == "plugged":
            return "plugged" if volts >= UNPLUGGED_V else "battery"
        return "plugged" if volts >= PLUGGED_V else "battery"

    def _keep(self, volts, low, high):
        """One row of the history, flushed to disk each time: the last row before the battery dies is the one that matters."""
        if not self._history:
            return
        try:
            fresh = not os.path.exists(self._history)
            with open(self._history, "a") as f:
                if fresh:
                    f.write("wall_epoch,uptime_s,volts,volts_min,volts_max,state\n")
                f.write(f"{self._wall():.0f},{self._uptime():.0f},{volts:.1f},{low:.1f},{high:.1f},{self.state}\n")
                f.flush()
                os.fsync(f.fileno())
        except OSError as ex:
            log.warning("could not write %s: %s", self._history, ex)

    def _save(self, volts):
        tmp = f"{self._path}.new"
        try:
            with open(tmp, "w") as f:
                json.dump({"volts": round(volts, 2), "state": self.state, "at": self._wall()}, f)
            os.replace(tmp, self._path)
        except OSError as ex:
            log.warning("could not write %s: %s", self._path, ex)


class ConditionWatch:
    """Keeps the governor's standing conditions equal to what the robot senses. Never raises: it runs in the motor loop."""

    def __init__(self, controller, power, clock=time.monotonic, flag=None):
        self._c, self._power, self._clock, self._flag = controller, power, clock, flag or HANDLED_FLAG
        self._due = -math.inf

    def tick(self):
        now = self._clock()
        if now < self._due:
            return
        self._due = now + CONDITION_EVERY_S
        self._c.condition("low_battery", self._power.state == "low")
        self._c.condition("held", os.path.exists(self._flag))


class Refused(RuntimeError):
    pass


def head_turn():
    """A measure for the governor: how many degrees the head turns between two sets of motor positions.

    One degree of a head motor can turn the head more than three degrees, so limiting each motor is not enough.
    It runs inside the daemon's 20 ms motor loop, up to eight times a tick, so it must be cheap: the solver is called directly
    and the start pose is solved once (the scipy version took 6 ms a call on the robot and held the loop at 37 Hz; this one 0.5 ms)."""
    from reachy_mini.kinematics import AnalyticalKinematics
    kinematics = AnalyticalKinematics()
    solve = kinematics.kin.forward_kinematics
    cached = [None, None]                       # the last start pose asked about, and its rotation

    def rotation(positions):
        angles = [math.radians(positions[name]) for name in HEAD]
        pose = None
        for _ in range(20):                     # the solver starts from its last answer: 20 rounds converge from anywhere
            pose = solve(angles[1:], angles[0])
        measure.solves += 1
        # squared up: the solver's matrix is a little off square, which read small turns as none
        u, _, vt = np.linalg.svd(np.array(pose)[:3, :3])
        return u @ vt

    def measure(before, after):
        try:
            key = tuple(before[name] for name in HEAD)
            if cached[0] != key:
                cached[0], cached[1] = key, rotation(before)
            apart = float(np.linalg.norm(rotation(after) - cached[1]))      # 2 * sqrt(2) * sin(turn / 2) for two rotations
            turn = math.degrees(2.0 * math.asin(min(1.0, apart / (2.0 * math.sqrt(2.0)))))
        except Exception:
            cached[0] = None
            return math.inf                     # a pose the robot cannot work out is not moved to
        return turn if math.isfinite(turn) else math.inf

    measure.solves = 0
    return measure


class GovernedController:
    """Pollen's motor controller, with every position write held until the governor has limited it."""

    def __init__(self, real, clock=time.monotonic):
        self._real, self._clock = real, clock
        # The governor is given a clock that never jumps: after a stalled tick it sees MAX_STEP_S, not the stall. A stall paid back
        # in one step was run by the motor at several times the limit, and the governor's own answer to a long gap is to start
        # again from rest; both made a turn a row of jolts.
        self._governed_now = 0.0
        self._governor = MotionGovernor(ACTUATORS, default_speed=MAX_DEG_PER_S, default_accel=ACCEL_DEG_S2, profiles=PROFILES,
                                        coupled=(Coupled("head", HEAD, head_turn(), MAX_DEG_PER_S),),
                                        clock=lambda: self._governed_now)
        self._pending = {}
        self._flushed_at = None
        self.in_tick = False
        self.lagging = False
        self._seen = None                       # (time, measured degrees) of the last tick, for the log
        self._measured_last = None              # the last good read, used while a read fails
        self._complained_at = -math.inf
        self._read_failed_at = None
        self._peak = {}
        self._logged_at = clock()

    def __getattr__(self, name):
        if name in ALLOWED:
            return getattr(self._real, name)
        raise Refused(f"{name} was refused: the motion governor cannot limit it. Add it to agent/governed_daemon.py with its limit.")

    def set_stewart_platform_position(self, values):
        self._ask({f"stewart_{n}": value for n, value in enumerate(values, 1)})

    def set_body_rotation(self, value):
        self._ask({"body_yaw": value})

    def set_antennas_positions(self, values):
        self._ask(dict(zip(("right_antenna", "left_antenna"), values)))

    def _ask(self, radians):
        for name, value in radians.items():
            if not math.isfinite(value):        # a solver gave no answer: that motor keeps its last target; the loop must not die of it
                self._complain(f"dropped a target for {name} that is not a number")
                continue
            self._pending[name] = math.degrees(value)
        if not self.in_tick:
            self.flush()

    def reset(self):
        self._governor.reset()
        self._pending = {}

    def condition(self, name, on):
        """Turn one of the shared standing conditions on or off. A change is logged once, with the speed it leaves."""
        if on == (name in self._governor.conditions()):
            return
        if on:
            self._governor.set_condition(name)
        else:
            self._governor.clear_condition(name)
        now = self._governor.conditions()
        log.info("governor: condition %s %s; motors at %d%% of full speed (%s)", name, "on" if on else "off",
                 round(100 * min(now.values(), default=1.0)), ", ".join(now) or "no condition on")

    def _complain(self, what):
        now = self._clock()
        if now - self._complained_at >= LOG_EVERY_S:
            self._complained_at = now
            log.warning("governor: %s", what)

    def _measured(self):
        """Where the motors are. A failed read gives the last good one: Pollen's loop forgives a read that fails for under a
        second and stops by itself after that, and this read sits outside its forgiveness. Raising here ended the motor loop on one
        serial hiccup ("Motor communication error", five times in two days, 2026-12-19)."""
        try:
            at = self._real.get_last_position()
        except RuntimeError as ex:
            if self._read_failed_at is None:
                self._read_failed_at = self._clock()
            self._complain(f"a motor read failed ({ex}); carrying on from the last one")
            return self._measured_last
        self._read_failed_at = None
        values = [at.body_yaw, *at.stewart, *at.antennas]
        self._measured_last = {a.name: math.degrees(value) for a, value in zip(ACTUATORS, values)}
        return self._measured_last

    def flush(self):
        pending, self._pending = self._pending, {}
        if not pending:
            return
        now = self._clock()
        if self._flushed_at is not None and now - self._flushed_at > STALE_S:
            self._governor.reset()
        self._governed_now += MAX_STEP_S if self._flushed_at is None else min(MAX_STEP_S, max(0.0, now - self._flushed_at))
        self._flushed_at = now
        measured = self._measured()
        if measured is None:                    # never read yet: nothing to start from, so nothing is sent this tick
            self._pending = pending
            return
        out = self._governor.step(pending, measured)
        self.lagging = not self._governor.settled
        radians = {name: math.radians(value) for name, value in out.items()}
        if "stewart_1" in radians:
            self._real.set_stewart_platform_position([radians[f"stewart_{n}"] for n in range(1, 7)])
        if "body_yaw" in radians:
            self._real.set_body_rotation(radians["body_yaw"])
        if "right_antenna" in radians:
            self._real.set_antennas_positions([radians["right_antenna"], radians["left_antenna"]])
        self._report(now, measured)

    def _report(self, now, measured):
        """The top speeds asked of the motors and read back from them, every few seconds of movement, so hardware can prove it."""
        # Speed is taken over at least MEASURE_S: two writes a millisecond apart (a write from outside the loop) read one motor
        # step as hundreds of degrees a second (the log said 1265 while a 60 ms sample of the same turn said 60, 2026-12-19).
        if self._seen is None or now - self._seen[0] > STALE_S:
            self._seen = (now, measured)
        elif now - self._seen[0] >= MEASURE_S:
            for name, value in measured.items():
                speed = abs(value - self._seen[1][name]) / (now - self._seen[0])
                if speed > 1.0:
                    self._peak[name] = max(self._peak.get(name, 0.0), speed)
            self._seen = (now, measured)
        if now - self._logged_at >= LOG_EVERY_S:
            self._logged_at = now
            commanded = {name: round(speed, 1) for name, speed in self._governor.take_peaks().items() if speed > 1.0}
            read = {name: round(speed, 1) for name, speed in self._peak.items()}
            self._peak = {}
            if commanded or read:
                log.info("governor: commanded peak deg/s %s; measured peak deg/s %s", commanded, read)


def apply(cls, clock=time.monotonic):
    """Put the governor on Pollen's RobotBackend class. A daemon this does not recognize is refused, so it cannot start unlimited."""
    missing = [name for name in NEEDED if not hasattr(cls, name)]
    if missing:
        raise Refused(f"Pollen's RobotBackend has no {', '.join(missing)}, so motion cannot be limited. Update the kit for this daemon version.")
    original_init = cls.__init__

    def __init__(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        self.c = GovernedController(self.c, clock)
        self.power = PowerWatch(self.c._real, clock, history=POWER_HISTORY)
        self.conditions = ConditionWatch(self.c, self.power, clock)

    def update(self, original):
        self.c.in_tick = True
        try:
            original(self)
        finally:
            self.c.in_tick = False
            self.conditions.tick()              # before the write, so a hold takes effect on this tick
            self.c.flush()
            self.power.tick()

    def restarting(original):
        def method(self, *args, **kwargs):
            self.c.reset()                      # torque or mode changes: the next write starts from the measured position
            return original(self, *args, **kwargs)
        return method

    original_update, original_goto = cls._update, cls.goto_target

    async def goto_target(self, *args, **kwargs):
        await original_goto(self, *args, **kwargs)
        for _ in range(SETTLE_POLLS):           # goto_sleep turns the motors off after this: arrive first
            await asyncio.sleep(0.02)
            if not self.c.lagging:
                return

    cls.__init__ = __init__
    cls._update = lambda self: update(self, original_update)
    cls.goto_target = goto_target
    for name in ("enable_motors", "disable_motors", "set_motor_torque_ids", "set_head_operation_mode", "set_antennas_operation_mode"):
        setattr(cls, name, restarting(getattr(cls, name)))
