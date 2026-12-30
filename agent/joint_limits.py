"""The joint table: the top speed, top acceleration and follow gap of every Reachy Mini joint. The one place these numbers live.

The governor logic is shared (commons bot-host motion_governor); this file is only this robot's data, read by governed_daemon.py inside
Pollen's daemon. Degrees, degrees a second, degrees a second squared. Change a number here and nowhere else.

Why these numbers:
- Head (body_yaw and the six stewart motors) and body: 120 deg/s and 700 deg/s^2. The owner chose 120 on 2026-12-20 after 30 and then 60
  felt too slow. The head as a whole is also held to 120 deg/s of real turning (governed_daemon.head_turn), which the motor limits alone
  do not give, because one degree of a head motor can turn the head more than three degrees.
- Antennas: 60 deg/s and 240 deg/s^2, half the head. A hand is on an antenna when the robot is woken by turning it, and a person's fingers
  are near it when it moves. The motors are the same Dynamixel XL330 as the head; the limit is a choice of gentleness, not of hardware.
  Full speed takes a quarter second to reach; a half turn (180 degrees) takes about three seconds.
- Follow gap: how far the command may run ahead of where the motor really is. Past it, a hand is holding or pushing the joint, and the
  command is pulled back to the measured position, so the motor never has a far goal to whip to when the hand lets go. The antennas are
  light and hand-turned, so theirs is small (4 degrees: at most that much catch-up, a twitch, never a spin, when a hand lets go); the head's is 10 degrees because it has weight and can lag a fast move.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class JointLimit:
    speed: float        # degrees a second
    accel: float        # degrees a second squared
    lead: float         # degrees the command may run ahead of the measured position when it is still, a hand being the cause
    lag: float = 0.1    # seconds a healthy motor trails its moving command; the allowed lead grows by speed times this (not a hand)
    hold_max: float = 0.0    # degrees the lead may grow while a joint stands at it, for a motor carrying a load (it runs P only)
    hold_rate: float = 0.0   # degrees a second it grows


# 5 degrees is all a short grab leaves to catch up; a loaded motor earns up to 20 more over a few seconds (owner's decision 2026-12-29).
HEAD = JointLimit(speed=120.0, accel=700.0, lead=5.0, hold_max=20.0, hold_rate=5.0)
BODY = JointLimit(speed=120.0, accel=700.0, lead=5.0, hold_max=20.0, hold_rate=5.0)
ANTENNA = JointLimit(speed=60.0, accel=240.0, lead=4.0)

LIMITS = {
    "body_yaw": BODY,
    **{f"stewart_{n}": HEAD for n in range(1, 7)},
    "right_antenna": ANTENNA,
    "left_antenna": ANTENNA,
}

HEAD_TURN_DEG_PER_S = HEAD.speed        # the head as a whole, measured on the pose (head_turn in governed_daemon.py)


# The motors' own limit, a second layer under the software one. Every joint's Dynamixel XL330 keeps a Profile Velocity and a Profile
# Acceleration in RAM (control table addresses 112 and 108, four bytes each, little endian) that cap how fast it moves toward any goal,
# whatever the host sends, in the position mode Pollen uses (operating mode 3 in hardware_config.yaml). 0 means no cap. They are set a
# little above the software limit (the margin below), so the software layer does the shaping and the motor only stops a path that
# skipped it. RAM resets when the motor loses power, so governed_daemon.MotorProfile writes them at start, before every torque-on and
# again every few seconds if the motor reports something else.
PROFILE_MARGIN = 1.5
PROFILE_VELOCITY_ADDR, PROFILE_ACCELERATION_ADDR = 112, 108
VELOCITY_DEG_S_PER_UNIT = 0.229 * 6.0               # 0.229 rev/min a unit, 6 degrees a second per rev/min
ACCELERATION_DEG_S2_PER_UNIT = 214.577 * 6.0 / 60.0  # 214.577 rev/min^2 a unit

# The governor's joint names to the motor names in Pollen's hardware_config.yaml (ids 10 to 18).
MOTOR_NAME = {"body_yaw": "body_rotation", **{f"stewart_{n}": f"stewart_{n}" for n in range(1, 7)},
              "right_antenna": "right_antenna", "left_antenna": "left_antenna"}


def profile_units(joint):
    """(profile velocity, profile acceleration) register values for a joint: its limits times the margin, at least 1 (0 would mean no cap).

    The antennas get (0, 0), no cap, as stock: with a cap in the motor the left servo kept shaking around a still goal (2026-12-29).
    The zeros are written like any other value, so a cap left in a motor from an earlier version is cleared."""
    limit = LIMITS[joint]
    if limit is ANTENNA:
        return 0, 0
    return (max(1, round(limit.speed * PROFILE_MARGIN / VELOCITY_DEG_S_PER_UNIT)),
            max(1, round(limit.accel * PROFILE_MARGIN / ACCELERATION_DEG_S2_PER_UNIT)))
