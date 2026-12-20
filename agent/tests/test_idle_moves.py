import math
import random

import numpy as np

import idle_moves


def test_a_move_comes_after_a_gap_and_never_the_same_one_twice():
    moves = idle_moves.IdleMoves(rng=random.Random(1), now=0.0)
    assert moves.due(idle_moves.GAP_S[0] - 1) is None
    now, seen = 0.0, []
    for _ in range(40):
        now += idle_moves.GAP_S[1] + 1
        kind, name = moves.due(now)
        assert name in (idle_moves.DANCES if kind == "dance" else idle_moves.EMOTIONS)
        assert moves.due(now + 1) is None
        seen.append(name)
    assert all(a != b for a, b in zip(seen, seen[1:]))
    assert len(set(seen)) > 8


def _yaw(deg):
    a = math.radians(deg)
    pose = np.eye(4)
    pose[:2, :2] = [[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]]
    return pose


def test_a_library_move_is_turned_to_where_the_head_looks():
    class Inner:
        duration = 2.0

        def evaluate(self, t):
            return _yaw(10), None, math.radians(5)

    head, antennas, body = idle_moves.aimed(object, Inner(), _yaw(70), 70, 160).evaluate(2.0)
    assert math.degrees(math.atan2(head[1, 0], head[0, 0])) == 80.0 or abs(math.degrees(math.atan2(head[1, 0], head[0, 0])) - 80) < 1e-6
    assert abs(math.degrees(body) - 75) < 1e-6
    assert list(antennas) == list(idle_moves.REST_ANTENNAS)
    assert abs(math.degrees(idle_moves.aimed(object, Inner(), _yaw(70), 158, 160).evaluate(0)[2]) - 160) < 1e-6
