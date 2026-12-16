"""The look-around programs move from where the robot really is, under the gate's limits, and never over a running move.

They used to call goto_target with a duration worked out from yaw 0, whatever the real pose, so a first move from 131 degrees
could be given one second.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import motion_gate  # noqa: E402

HERE = os.path.dirname(__file__)


def pose(yaw_deg, pitch_deg=0.0):
    y, p = math.radians(yaw_deg), math.radians(pitch_deg)
    return [[math.cos(y) * math.cos(p), -math.sin(y), math.cos(y) * math.sin(p), 0.0],
            [math.sin(y) * math.cos(p), math.cos(y), math.sin(y) * math.sin(p), 0.0],
            [-math.sin(p), 0.0, math.cos(p), 0.0], [0.0, 0.0, 0.0, 1.0]]


class FakeRobot:
    def __init__(self, yaw, body, pitch=0.0):
        self.yaw, self.body, self.pitch, self.gotos = yaw, body, pitch, []

    def get_current_head_pose(self):
        return pose(self.yaw, self.pitch)

    def get_current_joint_positions(self):
        return [math.radians(self.body), 0, 0, 0, 0, 0, 0], [0.0, 0.0]

    def goto_target(self, head=None, body_yaw=None, duration=None):
        self.gotos.append((head, body_yaw, duration))
        self.yaw, self.pitch, self.body = head[1], head[0], math.degrees(body_yaw)


def make_pose(pitch=0.0, yaw=0.0, degrees=True):
    return (pitch, yaw)


def test_the_pose_reader_gives_yaw_and_pitch_in_degrees():
    yaw, pitch = motion_gate.pose_yaw_pitch(pose(131.0, -8.0))
    assert abs(yaw - 131.0) < 1e-6 and abs(pitch - (-8.0)) < 1e-6


def test_the_larger_of_head_and_body_travel_sets_the_time():
    peak = motion_gate.CEILING_DEG_PER_S
    assert motion_gate.travel_seconds(-120.0, 0.0, -120.0, 0.0) >= 1.5 * 120.0 / peak
    assert motion_gate.travel_seconds(0.0, 10.0, -100.0, 10.0) >= 1.5 * 110.0 / peak      # the head is nearly there, the body is not
    assert motion_gate.travel_seconds(0.0, 0.0, 0.0, 0.0, -30.0, 20.0) >= 1.5 * 50.0 / peak
    assert motion_gate.travel_seconds(0.0, 1.0, 0.0, 1.0) == 1.0                           # never shorter than a second


def test_a_first_move_from_far_round_takes_its_real_time():
    robot, slept = FakeRobot(yaw=81.0, body=131.0), []
    assert motion_gate.goto_from_here(robot, make_pose, 0.0, 0.0, sleep=slept.append) == (0.0, 0.0)
    _head, body_yaw, duration = robot.gotos[0]
    assert duration >= 1.5 * 131.0 / motion_gate.CEILING_DEG_PER_S          # the body has 131 degrees to go
    assert slept == [duration]
    assert body_yaw == 0.0
    motion_gate.goto_from_here(robot, make_pose, 170.0, 0.0, sleep=slept.append)
    assert abs(robot.gotos[1][1] - math.radians(motion_gate.BODY_YAW_LIMIT_DEG)) < 1e-9      # the body stops at its own limit
    assert robot.gotos[1][2] >= 1.5 * 170.0 / motion_gate.CEILING_DEG_PER_S


def test_it_waits_for_a_running_move_and_gives_up_after_the_limit():
    answers, slept = [["a-move"], ["a-move"], []], []
    assert motion_gate.wait_until_still(lambda path: answers.pop(0), sleep=slept.append) is True
    assert len(slept) == 2
    asked = []

    def busy(path):
        asked.append(path)
        return ["a-move"]

    assert motion_gate.wait_until_still(busy, sleep=lambda s: None, limit_s=10.0) is False
    assert asked[0] == "/api/move/running"

    def broken(path):
        raise OSError("no daemon")

    assert motion_gate.wait_until_still(broken, sleep=lambda s: None) is True      # no answer is not a running move


def test_both_programs_move_only_through_the_gates_function():
    for path in (os.path.join(HERE, "..", "home_survey.py"), os.path.join(HERE, "..", "..", "scripts", "place-proof", "robot_sweep.py")):
        source = open(path).read()
        assert "robot.goto_target(" not in source, path
        assert "motion_gate.goto_from_here(" in source, path
        assert "motion_gate.wait_until_still(" in source, path
        assert "at = [0.0]" not in source, path
