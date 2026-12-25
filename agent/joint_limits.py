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
    lead: float         # degrees the command may run ahead of the measured position


HEAD = JointLimit(speed=120.0, accel=700.0, lead=10.0)
BODY = JointLimit(speed=120.0, accel=700.0, lead=10.0)
ANTENNA = JointLimit(speed=60.0, accel=240.0, lead=4.0)

LIMITS = {
    "body_yaw": BODY,
    **{f"stewart_{n}": HEAD for n in range(1, 7)},
    "right_antenna": ANTENNA,
    "left_antenna": ANTENNA,
}

HEAD_TURN_DEG_PER_S = HEAD.speed        # the head as a whole, measured on the pose (head_turn in governed_daemon.py)
