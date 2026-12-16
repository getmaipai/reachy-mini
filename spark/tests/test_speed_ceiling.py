"""One hard speed ceiling, 60 degrees a second (the owner raised it from 30 on 2026-12-16), at the last point every head and body target passes.

Owner's words, 2026-12-16: "its not the spinning, its the ridiculous speed we need to stop". No source is exempt, and a jump in
the target (an old target after another program moved the head, a reconnect) is ramped from where the robot really is.
"""
import math
import os
import random
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import home_body  # noqa: E402
import motion_gate  # noqa: E402

TICK = 1.0 / 60.0


def test_the_ceiling_is_sixty_degrees_a_second_for_planned_moves_too():
    assert motion_gate.CEILING_DEG_PER_S == 60.0
    assert motion_gate.MAX_DEG_PER_S == 60.0
    assert motion_gate.plan_duration(0.0, 60.0, 0.4) >= 1.5 * 60.0 / 60.0


def test_no_sequence_of_targets_moves_a_robot_that_follows_faster_than_the_ceiling():
    rng = random.Random(7)
    for _ in range(20):
        clock = [100.0]
        ceiling = motion_gate.SpeedCeiling(clock=lambda: clock[0])
        pose = [rng.uniform(-170, 170), rng.uniform(-30, 25), rng.uniform(-150, 150)]      # head yaw, head pitch, body yaw
        traveled, elapsed = [0.0, 0.0, 0.0], 0.0
        target = list(pose)
        for _ in range(600):
            if rng.random() < 0.05:                       # any source may ask for anything at any time
                target = [rng.uniform(-170, 170), rng.uniform(-30, 25), rng.uniform(-150, 150)]
            dt = rng.choice([TICK, TICK, TICK, 0.05, 0.5, 3.0])       # a stalled loop must not buy a big step
            clock[0] += dt
            out = ceiling.step(target, pose)
            for axis in range(3):
                moved = abs(out[axis] - pose[axis])
                assert moved <= 60.0 * min(dt, motion_gate.CEILING_MAX_TICK_S) + 1e-6
                traveled[axis] += moved
            pose = list(out)                              # the robot follows what it was sent
            elapsed += dt
        assert max(traveled) <= 60.0 * elapsed + 1e-6


def test_an_old_target_after_another_program_moved_the_head_is_ramped_from_where_the_robot_is():
    clock = [0.0]
    ceiling = motion_gate.SpeedCeiling(clock=lambda: clock[0])
    pose = [-7.0, -8.0, -7.0]
    for _ in range(30):                                   # the kit holds -7
        clock[0] += TICK
        pose = list(ceiling.step([-7.0, -8.0, -7.0], pose))
    pose = [-126.0, -8.0, -126.0]                         # another program took the body round; its move has just ended
    worst = 0.0
    for _ in range(60):                                   # one second of the kit's stale target
        clock[0] += TICK
        out = ceiling.step([-7.0, -8.0, -7.0], pose)
        worst = max(worst, abs(out[0] - pose[0]), abs(out[2] - pose[2]))
        pose = list(out)
    assert worst <= 60.0 * TICK + 1e-6                    # never a snap
    assert -126.0 < pose[0] <= -126.0 + 60.0 + 1e-6       # one second later it has come back 60 degrees at most
    assert -126.0 < pose[2] <= -126.0 + 60.0 + 1e-6


def test_a_robot_that_lags_is_not_sent_further_ahead_than_the_catch_up_allowance():
    clock = [0.0]
    ceiling = motion_gate.SpeedCeiling(clock=lambda: clock[0])
    stuck = [0.0, 0.0, 0.0]                               # the motors do not move at all
    out = stuck
    for _ in range(600):
        clock[0] += TICK
        out = ceiling.step([150.0, 0.0, 150.0], stuck)
    assert abs(out[0]) <= motion_gate.CEILING_LEAD_DEG + 60.0 * TICK + 1e-6
    assert abs(out[2]) <= motion_gate.CEILING_LEAD_DEG + 60.0 * TICK + 1e-6
    assert motion_gate.CEILING_LEAD_DEG <= 10.0


def turned(yaw_deg, pitch_deg=0.0):
    y, p = math.radians(yaw_deg), math.radians(pitch_deg)
    rz = np.array([[math.cos(y), -math.sin(y), 0, 0], [math.sin(y), math.cos(y), 0, 0], [0, 0, 1, 0], [0, 0, 0, 1.0]])
    ry = np.array([[math.cos(p), 0, math.sin(p), 0], [0, 1, 0, 0], [-math.sin(p), 0, math.cos(p), 0], [0, 0, 0, 1.0]])
    return rz @ ry


class FakeRobot:
    """Follows whatever reaches set_target at once: the worst case for speed."""

    def __init__(self, yaw, body):
        self.pose, self.body, self.sent = turned(yaw, -8.0), math.radians(body), []

    def get_current_head_pose(self):
        return self.pose

    def get_current_joint_positions(self):
        return [self.body, 0, 0, 0, 0, 0, 0], [0.0, 0.0]

    def set_target(self, head=None, antennas=None, body_yaw=None):
        self.sent.append((head, antennas, body_yaw))
        if head is not None:
            self.pose = head
        if body_yaw is not None:
            self.body = body_yaw


def test_every_set_target_of_the_robot_object_passes_the_ceiling():
    clock = [0.0]
    robot = FakeRobot(yaw=-126.0, body=-126.0)
    home_body.cap_set_target(robot, clock=lambda: clock[0])
    worst_head = worst_body = 0.0
    for _ in range(60):                                   # one second of a target 120 degrees away, whoever asked
        before = home_body.facing(robot.get_current_head_pose())[0], math.degrees(robot.body)
        clock[0] += TICK
        robot.set_target(head=turned(-7.0, -8.0), antennas=[0.1, -0.1], body_yaw=math.radians(-7.0))
        after = home_body.facing(robot.get_current_head_pose())[0], math.degrees(robot.body)
        worst_head, worst_body = max(worst_head, abs(after[0] - before[0])), max(worst_body, abs(after[1] - before[1]))
    assert worst_head <= 60.0 * TICK + 1e-4 and worst_body <= 60.0 * TICK + 1e-4
    assert abs(home_body.facing(robot.get_current_head_pose())[0] - (-126.0 + 60.0)) <= 1.0      # 60 degrees in one second
    assert robot.sent[-1][1] == [0.1, -0.1]               # antennas pass through untouched
    assert abs(home_body.facing(robot.get_current_head_pose())[1] - (-8.0)) <= 0.5               # the pitch it asked for is kept
