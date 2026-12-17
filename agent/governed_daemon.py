"""The one place every Reachy motor command passes, inside Pollen's daemon. governor.sh installs it.

Pollen's apps, gotos, recorded moves, wake and sleep moves and speech wobble all end in the motor writes of RobotBackend. Those
writes go through the shared motion governor (maipai_bot_host.motion_governor) here, so nothing moves faster than the limits,
whoever asked. The limits are set in this file and nowhere else: one maximum for every motor, the head's turning speed, and
the named exceptions (none today). A write the governor cannot limit is refused.
"""
import asyncio
import logging
import math
import time

import numpy as np

from maipai_bot_host.motion_governor import Actuator, Coupled, MotionGovernor

MAX_DEG_PER_S = 60.0            # every motor, antennas included, and the head as a whole (owner, 2026-12-16)
ACCEL_DEG_S2 = 300.0
STALE_S = 0.5                   # no write for this long: the last position may be wrong, start again from the measured one
SETTLE_POLLS = 400              # of 20 ms: how long a Pollen goto waits for the motors to arrive
LOG_EVERY_S = 5.0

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


class Refused(RuntimeError):
    pass


def head_turn():
    """A measure for the governor: how many degrees the head turns between two sets of motor positions.

    One degree of a head motor can turn the head more than three degrees, so limiting each motor is not enough."""
    from reachy_mini.kinematics import AnalyticalKinematics
    from scipy.spatial.transform import Rotation
    kinematics = AnalyticalKinematics()

    def rotation(positions):
        angles = np.radians([positions[name] for name in HEAD])
        # from_matrix squares it up: the solver's matrix is a little off square, which read small turns as none
        return Rotation.from_matrix(np.array(kinematics.fk(angles, no_iterations=20))[:3, :3])

    def measure(before, after):
        try:
            turn = rotation(after) * rotation(before).inv()
        except Exception:
            return math.inf                     # a pose the robot cannot work out is not moved to
        return math.degrees(turn.magnitude())

    return measure


class GovernedController:
    """Pollen's motor controller, with every position write held until the governor has limited it."""

    def __init__(self, real, clock=time.monotonic):
        self._real, self._clock = real, clock
        self._governor = MotionGovernor(ACTUATORS, default_speed=MAX_DEG_PER_S, default_accel=ACCEL_DEG_S2, profiles=PROFILES,
                                        coupled=(Coupled("head", HEAD, head_turn(), MAX_DEG_PER_S),), clock=clock)
        self._pending = {}
        self._flushed_at = None
        self.in_tick = False
        self.lagging = False
        self._seen = None                       # (time, measured degrees) of the last tick, for the log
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
        self._pending.update({name: math.degrees(value) for name, value in radians.items()})
        if not self.in_tick:
            self.flush()

    def reset(self):
        self._governor.reset()
        self._pending = {}

    def _measured(self):
        at = self._real.get_last_position()
        values = [at.body_yaw, *at.stewart, *at.antennas]
        return {a.name: math.degrees(value) for a, value in zip(ACTUATORS, values)}

    def flush(self):
        pending, self._pending = self._pending, {}
        if not pending:
            return
        now = self._clock()
        if self._flushed_at is not None and now - self._flushed_at > STALE_S:
            self._governor.reset()
        self._flushed_at = now
        measured = self._measured()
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
        if self._seen is not None and 0.0 < now - self._seen[0] <= STALE_S:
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

    def update(self, original):
        self.c.in_tick = True
        try:
            original(self)
        finally:
            self.c.in_tick = False
            self.c.flush()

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
