"""The one place every Reachy motor command passes, inside Pollen's daemon. governor.sh installs it.

Pollen's apps, gotos, recorded moves, wake and sleep moves and speech wobble all end in the motor writes of RobotBackend. Those
writes go through the shared motion governor (maipai_bot_host.motion_governor) here, so nothing moves faster than the limits,
whoever asked. The limits are set in this file and nowhere else: one maximum for every motor, the head's turning speed, and
the named exceptions (none today). The governor's standing conditions slow or hold every motor for a reason the robot can sense:
low_battery from the power reading below, held from the handling watch's flag. A write the governor cannot limit is refused.
"""
import asyncio
import collections
import json
import logging
import os
import queue
import struct
import math
import threading
import time

import numpy as np

from maipai_bot_host.motion_governor import Actuator, Coupled, MotionGovernor

import joint_limits

if not {"max_lead", "lead_lag", "hold_max"} <= set(Actuator.__dataclass_fields__) or not hasattr(MotionGovernor, "take_stalled"):       # a daemon venv with an older shared package must not start unlimited, nor half-limited
    raise RuntimeError("The shared package maipai-bot-host in the daemon's Python is older than 0.122.0, so the hand-hold limit is missing or mistakes tracking lag for a hand and "
                       "the motors are not governed. Run agent/install.sh again, which installs the pinned version, then restart the daemon.")

MAX_DEG_PER_S = joint_limits.HEAD_TURN_DEG_PER_S     # the head as a whole; every joint's own limit is in joint_limits.py
ACCEL_DEG_S2 = joint_limits.HEAD.accel
MAX_STEP_S = 0.03               # the motor loop ticks every 0.02 s; a later tick moves no further than this much time allows
STALE_S = 0.5                   # no write for this long: the last position may be wrong, start again from the measured one
STUCK_POLLS = 50               # of 20 ms: a goto stops waiting when the command has moved less than STUCK_DEG in this long (a held or dead motor)
STUCK_DEG = 1.0
STUCK_COMMANDED_DEG_S, STUCK_MEASURED_DEG_S, STUCK_OTHERS_DEG_S = 30.0, 3.0, 15.0     # a motor asked for this, that did not move, beside two that did
SETTLE_POLLS = 400              # of 20 ms: how long a Pollen goto waits for the motors to arrive
LOG_EVERY_S = 5.0
MEASURE_S = 0.06                # the measured speed in the log is an average over at least this long

TRACE_JOINTS = ("body_yaw",) + tuple(f"stewart_{n}" for n in range(1, 7)) + ("right_antenna", "left_antenna")
HEAD = ("body_yaw",) + tuple(f"stewart_{n}" for n in range(1, 7))
ACTUATORS = tuple(
    Actuator(name, joint_limits.LIMITS[name].speed, joint_limits.LIMITS[name].accel, "head" if name in HEAD else None, joint_limits.LIMITS[name].lead, joint_limits.LIMITS[name].lag,
             joint_limits.LIMITS[name].hold_max, joint_limits.LIMITS[name].hold_rate)
    for name in HEAD + ("right_antenna", "left_antenna"))
# Every joint's numbers are in joint_limits.py. A temporary exception is a Profile here, with when it applies and how long it
# may last. Nothing turns one on today: there is no sensor that could tell the robot it is, say, riding in a car.
PROFILES = ()

# What the daemon may ask of the controller besides positions: reading, torque off and modes. Nothing here moves a motor to a place.
# Switching torque ON is not here: it is a method of GovernedController that first pins every goal to where the motor is.
ALLOWED = frozenset({
    "async_read_raw_bytes", "async_write_pid_gains", "close", "disable_torque", "disable_torque_on_ids", "is_torque_enabled",
    "set_antennas_operating_mode", "set_stewart_platform_operating_mode", "set_body_rotation_operating_mode",
    "set_antennas_goal_current", "set_stewart_platform_goal_current", "set_body_rotation_goal_current",
    "get_stats", "get_motor_name_id", "get_last_position", "get_stewart_platform_operating_mode",
})
NEEDED = ("_update", "enable_motors", "disable_motors", "set_motor_torque_ids", "set_head_operation_mode",
          "set_antennas_operation_mode", "goto_target")

log = logging.getLogger("maipai.governor")

_disk_jobs = queue.Queue()
_disk_worker_started = False
_disk_worker_lock = threading.Lock()


def _disk_worker():
    while True:
        function, args = _disk_jobs.get()
        try:
            function(*args)
        except Exception as ex:
            log.warning("governor: background status write failed: %s", ex)
        finally:
            _disk_jobs.task_done()


def _defer_disk(function, *args):
    """Keep status-file serialization and disk flushes out of the motor loop."""
    global _disk_worker_started
    if not _disk_worker_started:
        with _disk_worker_lock:
            if not _disk_worker_started:
                threading.Thread(target=_disk_worker, name="governor-disk", daemon=True).start()
                _disk_worker_started = True
    _disk_jobs.put_nowait((function, args))


def _write_caps(path, motors):
    with open(f"{path}.new", "w") as f:
        json.dump({"pid": os.getpid(), "at": time.time(), "motors": motors}, f, sort_keys=True)
    os.replace(f"{path}.new", path)

# Power. The robot has no battery gauge. Every motor reports the voltage it is fed (register 144, tenths of a volt), which is read here
# every POWER_EVERY_S whatever the robot is doing and left in POWER_FILE for the agent. Measured 2026-12-20, asleep: plugged in 7.3 V,
# unplugged 6.6 V. The thresholds below are starting values, not a calibration: a log across one full discharge sets them. No percentage
# is given because none has been measured.
POWER_EVERY_S = 10.0
POWER_LOG_S = 60.0
POWER_FILE = "/tmp/maipai-power.json"
# The governor's own heartbeat, written every BEAT_EVERY_S by the motor loop. The agent (motion_gate.governed) sends no move unless it is
# fresh: a governor that crashed or a daemon that came up without it leaves no beat, so nothing is sent.
BEAT_FILE = os.environ.get("AGENT_GOVERNOR_BEAT", "/tmp/maipai-governor.json")
BEAT_EVERY_S = 1.0
# What this daemon process loaded, written once at start: its pid and the hash of governed_daemon.py and joint_limits.py as read then. governor.sh
# compares it with the files on disk, so a kit update (or a rollback that kept old file times) restarts the daemon exactly when its code is stale.
LOADED_FILE = os.environ.get("AGENT_GOVERNOR_LOADED", "/tmp/maipai-governor-loaded")
CAPS_FILE = os.environ.get("AGENT_GOVERNOR_CAPS", "/tmp/maipai-governor-caps.json")     # each motor's speed-cap state, for a read that needs no journal
# A move trace for fitting the motor model to the real robot: per tick while something moves, the time, every joint's commanded and
# measured position, and which joints the lead clamp acted on. The last TRACE_ROWS ticks (30 s) are kept, in memory, and written to
# TRACE_FILE while moving (every TRACE_EVERY_S) and once when the motion ends. Nothing is stored or written while the robot is still.
TRACE_FILE = os.environ.get("AGENT_GOVERNOR_TRACE", "/tmp/maipai-governor-trace.json")
TRACE_ROWS = 1500
TRACE_EVERY_S = 5.0
TRACE_QUIET_S = 1.0
PROFILE_RETRIES = 3                         # a motor whose read failed or differed is read again on the next ticks, this many times
UNCONFIRMED_AFTER_S, UNCONFIRMED_EVERY_S = 20.0, 30.0       # a motor never read back as written is named after this long, then this often
PROFILE_EVERY_S = 1.0                       # one motor is read back each time, so every motor is checked every nine seconds, never nine reads in one tick
POWER_HISTORY = os.path.expanduser("~/maipai-agent/power-history.csv")   # one row a minute, kept across restarts: a discharge curve
POWER_REGISTER, POWER_BYTES = 144, 2
PLUGGED_V, UNPLUGGED_V = 7.0, 6.8       # plugged in from 7.0 up; battery once it falls under 6.8
LOW_V, LOW_CLEAR_V = 6.3, 6.5           # 3.15 V a cell on a two-cell pack; clears from 6.5 up

# Motor temperature. Every motor reports its own (register 146, one byte, degrees C; the XL330 and XC330 control tables). One motor is
# read every MOTOR_TEMP_EVERY_S on the daemon's own controller, never a second serial user, and left in MOTOR_TEMP_FILE for the agent.
# The motors cut their own torque at their Temperature Limit (70 C by default), which would drop the head, so the rest starts well before:
# hot from MOTOR_HOT_C, until every motor is under MOTOR_COOL_C. Both are starting values, not measured on the robot.
MOTOR_TEMP_FILE = "/tmp/maipai-motor-temps.json"     # the same file as agent/thermal_shed.py
MOTOR_TEMP_REGISTER = 146
MOTOR_TEMP_EVERY_S = 1.0
MOTOR_TEMP_STALE_S = 60.0
MOTOR_HOT_C, MOTOR_COOL_C = 60.0, 55.0

# Standing conditions (maipai_bot_host.motion_governor.CONDITIONS, the names every MaiPai bot uses). Each is looked at every
# CONDITION_EVERY_S and set or cleared on the governor, with one log line per change. low_battery (half speed) follows PowerWatch's
# "low". hot (half speed) follows MotorTempWatch. held (no movement) follows the file the agent's handling watch keeps while the robot is held or lying down; the agent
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
        _defer_disk(self._save, volts)
        if now - self._row_at >= POWER_LOG_S:
            self._row_at = now
            _defer_disk(self._keep, volts, low, high)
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


class MotorTempWatch:
    """Reads one motor's temperature at a time and says whether any motor is hot. Never raises: it runs in the motor loop."""

    def __init__(self, controller, clock=time.monotonic, wall=time.time, path=MOTOR_TEMP_FILE):
        self._c, self._clock, self._wall, self._path = controller, clock, wall, path
        self._due = -math.inf
        self._failed_at = -math.inf
        self._next = 0
        self._seen = {}                      # motor name -> (degrees C, when)
        self.hot = False

    def tick(self):
        now = self._clock()
        if now < self._due:
            return
        self._due = now + MOTOR_TEMP_EVERY_S
        try:
            motors = sorted(self._c.get_motor_name_id().items(), key=lambda item: item[1])
            name, motor_id = motors[self._next % len(motors)]
            self._next += 1
            self._seen[name] = (float(bytes(self._c.async_read_raw_bytes(motor_id, MOTOR_TEMP_REGISTER, 1))[0]), now)
        except Exception as ex:
            if now - self._failed_at >= POWER_LOG_S:
                self._failed_at = now
                log.warning("could not read a motor temperature: %s", ex)
        self._seen = {name: seen for name, seen in self._seen.items() if now - seen[1] <= MOTOR_TEMP_STALE_S}
        hottest = max((celsius for celsius, _ in self._seen.values()), default=None)
        was = self.hot
        self.hot = hottest is not None and hottest >= (MOTOR_COOL_C if was else MOTOR_HOT_C)
        if self.hot != was:
            log.info("motor temperature: %s", f"hot, {hottest:.0f} C; resting" if self.hot else "no longer hot")
        motors_now = [{"name": name.replace("_", " "), "celsius": celsius, "hot_threshold_c": MOTOR_HOT_C}
                      for name, (celsius, _) in self._seen.items()]
        _defer_disk(self._save, motors_now, self.hot, self._wall())

    def _save(self, motors, hot, at):
        tmp = f"{self._path}.new"
        try:
            with open(tmp, "w") as f:
                json.dump({"motors": motors, "hot": hot, "at": at}, f)
            os.replace(tmp, self._path)
        except OSError as ex:
            log.warning("could not write %s: %s", self._path, ex)


class ConditionWatch:
    """Keeps the governor's standing conditions equal to what the robot senses. Never raises: it runs in the motor loop."""

    def __init__(self, controller, power, clock=time.monotonic, flag=None, temps=None):
        self._c, self._power, self._clock, self._flag = controller, power, clock, flag or HANDLED_FLAG
        self._temps = temps
        self._due = -math.inf

    def tick(self):
        now = self._clock()
        if now < self._due:
            return
        self._due = now + CONDITION_EVERY_S
        self._c.condition("low_battery", self._power.state == "low")
        self._c.condition("held", os.path.exists(self._flag))
        if self._temps is not None:
            self._c.condition("hot", self._temps.hot)


class MotorProfile:
    """The motors' own speed cap (Profile Velocity and Profile Acceleration, joint_limits.py), kept in force under the software limit.

    Never raises: a motor that does not answer is reported and tried again; the software limit still holds. Reads one motor back every
    PROFILE_EVERY_S and writes again what differs (a motor that lost power forgets it), logging each correction once."""

    def __init__(self, controller, clock=time.monotonic):
        self._c, self._clock = controller, clock
        self._due = -math.inf
        self._failed_at = {}                                                       # per message: one motor's complaint never hides another's
        self._next = 0
        self._again = None                                                         # a motor whose read failed or differed is read again on the next tick
        self._tries = 0
        self._started = None
        self._unconfirmed_at = -math.inf
        self._state = {}                                                           # joint -> "written", "confirmed", "differed" or "failed"
        self._caps_path = None
        self._seen = set()                                                         # joints whose read-back has been logged once

    def _ids(self):
        ids = self._c.get_motor_name_id()
        return {joint: ids[motor] for joint, motor in joint_limits.MOTOR_NAME.items() if motor in ids}

    @staticmethod
    def _wanted(joint):
        velocity, accel = joint_limits.profile_units(joint)
        return accel.to_bytes(4, "little") + velocity.to_bytes(4, "little")        # address 108, then 112: one write of eight bytes

    def apply(self):
        """Write the caps to every motor now; True when every write went through."""
        ok = True
        try:
            ids = self._ids()
        except Exception as ex:
            self._complain(f"could not look up the motors to cap their speed: {ex}")
            return False
        for joint, motor_id in ids.items():
            try:
                self._c.async_write_raw_bytes(motor_id, joint_limits.PROFILE_ACCELERATION_ADDR, list(self._wanted(joint)))
            except Exception as ex:
                ok = False
                self._complain(f"could not set the speed cap of {joint}: {ex}", key=joint + " set")
        for joint in ids:
            self._note(joint, "written")
        if ok and ids:
            log.info("governor: speed caps written to %d motors (%s)", len(ids), ", ".join(sorted(ids)))
        return ok

    def tick(self):
        now = self._clock()
        if now < self._due:
            return
        self._due = now + PROFILE_EVERY_S
        if self._started is None:
            self._started = now
        try:
            ids = self._ids()
        except Exception as ex:
            self._complain(f"could not look up the motors to check their speed cap: {ex}")
            return
        order = sorted(ids)
        if self._again in ids and self._tries < PROFILE_RETRIES:
            joint, self._tries = self._again, self._tries + 1        # the motor that failed or differed: ask again now, not nine seconds from now
        else:
            joint = order[self._next % len(order)] if order else None
            self._next += 1
            self._again, self._tries = None, 0
        self._warn_unconfirmed(now, ids)
        for joint, motor_id in ([(joint, ids[joint])] if joint else []):
            want = self._wanted(joint)
            try:
                have = bytes(self._c.async_read_raw_bytes(motor_id, joint_limits.PROFILE_ACCELERATION_ADDR, 8))
                if have != want:
                    self._note(joint, "differed")
                    self._again = joint
                    self._c.async_write_raw_bytes(motor_id, joint_limits.PROFILE_ACCELERATION_ADDR, list(want))
                    log.warning("governor: the motor of %s had speed cap %s (acceleration, velocity units), not %s; set it again",
                                joint, (int.from_bytes(have[:4], "little"), int.from_bytes(have[4:], "little")),
                                (int.from_bytes(want[:4], "little"), int.from_bytes(want[4:], "little")))
                else:
                    self._note(joint, "confirmed")
                    self._again = None
                if have == want and joint not in self._seen:
                    self._seen.add(joint)
                    log.info("governor: read back from the motor of %s: speed cap %s (acceleration, velocity units) as written",
                             joint, (int.from_bytes(have[:4], "little"), int.from_bytes(have[4:], "little")))
            except Exception as ex:
                self._again = joint
                self._note(joint, "failed")
                self._complain(f"could not check the speed cap of {joint}: {ex}", key=joint)

    def _note(self, joint, state):
        """Keep each motor's state in CAPS_FILE, so a person can read it from the robot without the journal (which drops lines under load)."""
        if self._state.get(joint) == state:
            return
        self._state[joint] = state
        _defer_disk(_write_caps, self._caps_path or CAPS_FILE, dict(self._state))

    def _warn_unconfirmed(self, now, ids):
        """A motor whose speed cap has not once been read back as written is named every UNCONFIRMED_EVERY_S, so one silent motor cannot hide."""
        if now - self._started < UNCONFIRMED_AFTER_S or now - self._unconfirmed_at < UNCONFIRMED_EVERY_S:
            return
        missing = sorted(set(ids) - self._seen)
        if missing:
            self._unconfirmed_at = now
            log.warning("governor: the speed cap of %s has not been confirmed by a read back from the motor", ", ".join(missing))

    def _complain(self, what, key=None):
        now = self._clock()
        key = key or what
        if now - self._failed_at.get(key, -math.inf) >= LOG_EVERY_S:
            self._failed_at[key] = now
            log.warning("governor: %s", what)


class MoveTrace:
    """Per-tick commanded and measured positions of a governed move, kept off the journal. Never raises."""

    def __init__(self, clock=time.monotonic, path=None):
        self._clock, self._path = clock, path
        self._rows = collections.deque(maxlen=TRACE_ROWS)
        self._moving_at = -math.inf          # the last tick something moved
        self._written_at = -math.inf
        self._dirty = False

    def tick(self, now, joints, commanded, measured, acted, moving):
        if moving:
            self._moving_at = now
        elif now - self._moving_at > TRACE_QUIET_S:
            if self._dirty:                  # the motion has ended: write what was kept, once
                self._save(now, joints)
            return
        row = [round(now, 3)]
        for name in joints:
            row += [round(commanded.get(name, 0.0), 2), round(measured.get(name, 0.0), 2)]
        row.append([i for i, name in enumerate(joints) if name in acted])
        self._rows.append(row)
        self._dirty = True
        if now - self._written_at >= TRACE_EVERY_S:
            self._save(now, joints)

    def _save(self, now, joints):
        # Mark it written and copy the rows here, on the motor loop: a slow disk must not queue a write every tick.
        self._written_at, self._dirty = now, False
        _defer_disk(self._write, tuple(joints), list(self._rows))

    def _write(self, joints, rows):
        try:
            path = self._path or TRACE_FILE
            with open(f"{path}.new", "w") as f:
                json.dump({"pid": os.getpid(), "joints": list(joints), "row": "time, then command and measured degrees per joint, then the joint "
                           "indexes the lead clamp acted on", "rows": rows}, f, separators=(",", ":"))
            os.replace(f"{path}.new", path)
        except Exception:
            pass


class Beat:
    """Says, in BEAT_FILE, that the governor is running: the agent sends no move without a fresh one. Never raises."""

    def __init__(self, clock=time.monotonic, wall=time.time, path=None):
        self._clock, self._wall, self._path = clock, wall, path
        self._due = -math.inf

    def tick(self):
        now = self._clock()
        if now < self._due:
            return
        self._due = now + BEAT_EVERY_S
        path = self._path or BEAT_FILE
        _defer_disk(self._write, path)

    def _write(self, path):
        try:
            with open(f"{path}.new", "w") as f:
                json.dump({"at": self._wall(), "pid": os.getpid()}, f)
            os.replace(f"{path}.new", path)
        except OSError as ex:
            log.warning("could not write %s: %s", path, ex)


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
        # The motor loop and Pollen's HTTP threads (a lift turns the motors off) both reach the governor. A reset from the HTTP thread
        # that cleared its state under a running step killed the motor loop with KeyError 'stewart_1' (2026-12-25): one lock for both.
        self._lock = threading.RLock()
        self._flushed_at = None
        self.in_tick = False
        self.lagging = False
        self._seen = None                       # (time, measured degrees) of the last tick, for the log
        self._measured_last = None              # the last good read, used while a read fails
        self._complained_at = -math.inf
        self._read_failed_at = None
        self.profile = MotorProfile(real, clock)
        self._peak = {}
        self._logged_at = clock()
        self._rebased = {}
        self._stalled = {}                     # the rebased joints that were not following: only these are "held or pushed"
        self._last_out = None
        self.traveled = 0.0                    # degrees the command has moved in all, so a goto can tell a move that goes on from one that is stuck
        self.trace = MoveTrace(clock)

    def __getattr__(self, name):
        if name in ALLOWED:
            return getattr(self._real, name)
        raise Refused(f"{name} was refused: the motion governor cannot limit it. Add it to agent/governed_daemon.py with its limit.")

    def _pin(self):
        with self._lock:
            self._pin_locked()

    def _pin_locked(self):
        """Set every goal register to where its motor is now, and start the governor again from there. Torque on with a goal that is not
        the present position makes the motor race to it at its own top speed: a hand-turned antenna snapped back to the goal it had before
        it was turned. Pollen pins on most paths but not on a per-motor torque call, so the pin is made here, once, for every path."""
        at = self._real.get_last_position()
        self._real.set_stewart_platform_position(list(at.stewart))
        self._real.set_body_rotation(at.body_yaw)
        self._real.set_antennas_positions(list(at.antennas))
        self._governor.reset()
        self._pending = {}

    def _torque_on(self, name, *args):
        self.profile.apply()                    # the motors' own speed cap goes in before torque, then the goals are pinned
        self._pin()
        return getattr(self._real, name)(*args)

    def enable_torque(self):
        return self._torque_on("enable_torque")

    def enable_torque_on_ids(self, ids):
        return self._torque_on("enable_torque_on_ids", ids)

    def enable_antennas(self, on=True):
        return self._torque_on("enable_antennas", on) if on else self._real.enable_antennas(on)

    def enable_body_rotation(self, on=True):
        return self._torque_on("enable_body_rotation", on) if on else self._real.enable_body_rotation(on)

    def enable_stewart_platform(self, on=True):
        return self._torque_on("enable_stewart_platform", on) if on else self._real.enable_stewart_platform(on)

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
        with self._lock:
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
            if self._clock() - self._read_failed_at >= STALE_S:
                self._pending = {}
                return None
            return self._measured_last
        self._read_failed_at = None
        values = [at.body_yaw, *at.stewart, *at.antennas]
        self._measured_last = {a.name: math.degrees(value) for a, value in zip(ACTUATORS, values)}
        return self._measured_last

    def flush(self):
        with self._lock:
            self._flush()

    def _flush(self):
        pending, self._pending = self._pending, {}
        if not pending:
            return
        now = self._clock()
        if self._flushed_at is not None and now - self._flushed_at > STALE_S:
            self._governor.reset()
        self._governed_now += MAX_STEP_S if self._flushed_at is None else min(MAX_STEP_S, max(0.0, now - self._flushed_at))
        self._flushed_at = now
        measured = self._measured()
        if measured is None:                    # never read yet or stale: nothing to send this tick
            self._pending = pending
            return
        out = self._governor.step(pending, measured)
        self.lagging = not self._governor.settled
        if self._last_out is not None:
            self.traveled += sum(abs(value - self._last_out.get(name, value)) for name, value in out.items())
        self._last_out = dict(out)
        acted = self._governor.take_rebased()
        for name, gap in acted.items():
            self._rebased[name] = max(self._rebased.get(name, 0.0), gap)
        for name, gap in self._governor.take_stalled().items():
            self._stalled[name] = max(self._stalled.get(name, 0.0), gap)
        moving = self.lagging or any(abs(out[n] - measured.get(n, out[n])) > 0.3 for n in out)
        self.trace.tick(now, [n for n in TRACE_JOINTS if n in out], out, measured, acted, moving)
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
            for name, (asked, limit) in sorted(self._governor.take_limited().items()):
                log.info("governor: stretched %s: asked %.0f deg/s, limit %.0f deg/s; it takes longer, it is not dropped", name, asked, limit)
            rebased, self._rebased = self._rebased, {}
            stalled, self._stalled = self._stalled, {}
            commanded = {name: round(speed, 1) for name, speed in self._governor.take_peaks().items() if speed > 1.0}
            read = {name: round(speed, 1) for name, speed in self._peak.items()}
            self._peak = {}
            # One motor commanded fast that did not move while the others did is not a hand and not a speed limit: a servo in error,
            # unpowered or jammed (stewart_2 after a carry, 2026-12-25). Say so, and do not call it "held or pushed".
            others_moved = sum(1 for speed in read.values() if speed >= STUCK_OTHERS_DEG_S) >= 2
            dead = sorted(n for n, gap in rebased.items() if others_moved and commanded.get(n, 0.0) >= STUCK_COMMANDED_DEG_S
                          and read.get(n, 0.0) < STUCK_MEASURED_DEG_S)
            for name in dead:
                log.warning("governor: %s is not responding: it was commanded up to %.0f deg/s and moved %.1f deg/s while other motors moved; "
                            "check it for a hardware error or a jam, and turn the robot off and on", name, commanded[name], read.get(name, 0.0))
            for name, gap in sorted(stalled.items()):     # not every pull-back: a motor that only trails a move is not held
                if name not in dead:
                    log.info("governor: %s is held or pushed %.0f deg off its command; the command follows it, so it cannot whip when let go", name, gap)
            if commanded or read:
                log.info("governor: commanded peak deg/s %s; measured peak deg/s %s", commanded, read)


def record_loaded(path=None):
    """Say, in LOADED_FILE, which governor code this process runs. Never raises: a missing record only means a restart at the next check."""
    import hashlib
    here = os.path.dirname(os.path.abspath(__file__))
    lines = [f"pid {os.getpid()}"]
    try:
        for name in ("governed_daemon.py", "joint_limits.py"):
            with open(os.path.join(here, name), "rb") as f:
                lines.append(f"{name} {hashlib.sha256(f.read()).hexdigest()}")
        target = path or LOADED_FILE
        with open(f"{target}.new", "w") as f:
            f.write("\n".join(lines) + "\n")
        os.replace(f"{target}.new", target)
    except Exception as ex:
        log.warning("governor: could not record which governor code this daemon loaded (%s); the next deploy restarts the daemon", ex)


def apply(cls, clock=time.monotonic):
    """Put the governor on Pollen's RobotBackend class. A daemon this does not recognize is refused, so it cannot start unlimited."""
    if getattr(cls, "_maipai_governed", False):
        return                                  # Pollen's backend file can carry the patch twice (an old kit name and the agent name): once is enough
    missing = [name for name in NEEDED if not hasattr(cls, name)]
    if missing:
        raise Refused(f"Pollen's RobotBackend has no {', '.join(missing)}, so motion cannot be limited. Update the kit for this daemon version.")
    cls._maipai_governed = True
    record_loaded()
    original_init = cls.__init__

    def __init__(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        self.c = GovernedController(self.c, clock)
        self.power = PowerWatch(self.c._real, clock, history=POWER_HISTORY)
        self.temps = MotorTempWatch(self.c._real, clock)
        self.conditions = ConditionWatch(self.c, self.power, clock, temps=self.temps)
        self.beat = Beat(clock)
        self.c.profile.apply()                  # at start: the cap is in the motors before any move is asked for

    def update(self, original):
        self.c.in_tick = True
        try:
            original(self)
        finally:
            self.c.in_tick = False
            self.conditions.tick()              # before the write, so a hold takes effect on this tick
            self.c.flush()
            self.c.profile.tick()
            self.beat.tick()                    # only after a flush that did not raise: a governor that crashes leaves no beat
            self.power.tick()
            self.temps.tick()

    def restarting(original):
        def method(self, *args, **kwargs):
            self.c.reset()                      # torque or mode changes: the next write starts from the measured position
            return original(self, *args, **kwargs)
        return method

    original_update, original_goto = cls._update, cls.goto_target

    async def goto_target(self, *args, **kwargs):
        await original_goto(self, *args, **kwargs)
        mark = self.c.traveled
        for poll in range(1, SETTLE_POLLS + 1):  # goto_sleep turns the motors off after this: arrive first
            await asyncio.sleep(0.02)
            if not self.c.lagging:
                return
            if poll % STUCK_POLLS == 0:          # one motor that never arrives must not hold every move for the full wait
                if self.c.traveled - mark < STUCK_DEG:
                    return
                mark = self.c.traveled

    cls.__init__ = __init__
    cls._update = lambda self: update(self, original_update)
    cls.goto_target = goto_target
    for name in ("enable_motors", "disable_motors", "set_motor_torque_ids", "set_head_operation_mode", "set_antennas_operation_mode"):
        setattr(cls, name, restarting(getattr(cls, name)))
