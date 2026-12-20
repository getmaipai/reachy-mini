"""The antennas never step: the idle sway starts from where they are, and a face lock does not restart it every few seconds.

Seen by the owner on c00ec6b2, 2026-12-16: the antennas shake a little while the robot is awake. Each head move held the antennas
where they were measured, and the idle sway after it began at its own rest angle at once, a step of up to 10 degrees. The face
lock sent a move every 2 to 4 seconds because the head did not reach the pitch it asked for, so the step kept coming.
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import home_body  # noqa: E402

TICK = 1.0 / 60.0


class Base:
    def __init__(self, **kwargs):
        self.kwargs = kwargs


def idle_from(held_deg):
    held = np.radians(held_deg)
    home_body.note_presence()                 # somebody is around: not tired
    return home_body.idle_at(Base, lambda *a, **k: a, 0.0, -8.0)(start_antennas=held, target_antennas=held), held


def test_the_idle_sway_starts_from_where_the_antennas_were_held():
    for held_deg in ([-20.0, 20.0], [0.0, 0.0], [-3.0, 14.0]):
        idle, held = idle_from(held_deg)
        first = idle.evaluate(0.0)[1]
        assert np.allclose(first, held, atol=1e-9), held_deg


def test_the_antennas_never_step_when_the_idle_sway_takes_over():
    idle, held = idle_from([-20.0, 20.0])
    last, worst = held, 0.0
    for tick in range(int(20.0 / TICK)):
        now = np.array(idle.evaluate(tick * TICK)[1], dtype=float)
        worst = max(worst, float(np.max(np.abs(now - last))))
        last = now
    assert math.degrees(worst) <= 0.85                    # Pollen's sway peaks at 47 degrees a second (0.79 a tick); a step would be several degrees


def test_the_idle_sway_is_still_alive_after_it_has_eased_in():
    import random
    random.seed(3)
    idle, _held = idle_from([-20.0, 20.0])
    left = [float(idle.evaluate(5.0 + i * 0.1)[1][0]) for i in range(2000)]    # 200 s: a burst of life comes inside it
    assert math.degrees(max(left) - min(left)) > 8.0
    assert abs(math.degrees(sorted(left)[len(left) // 2]) + 10.0) < 2.0        # and it rests at its rest angle between bursts


def test_a_face_lock_does_not_send_a_move_again_for_a_head_that_stays_short():
    aim, moves = (-25.0, -9.5), 0
    for i in range(40):                                   # the head stays near -21.6 whatever is asked; the reading wobbles
        measured = (-27.0 + 0.5 * math.sin(i), -21.6 + 0.5 * math.cos(i * 1.7))
        new = home_body.face_aim(aim, (0.0, 9.0), measured)
        if new is not None:
            moves += 1
            aim = new
    assert moves <= 2


def test_pollens_own_breathing_gets_our_calm_antennas():
    class Stock:
        def __init__(self, pose):
            self.pose, self.antenna_sway_amplitude, self.antenna_frequency = pose, math.radians(15), 0.5

    moves = type("moves", (), {"BreathingMove": Stock})
    home_body.calm_stock_breathing(moves)
    home_body.calm_stock_breathing(moves)                 # twice is once
    made = Stock("here")
    assert made.pose == "here"
    assert round(math.degrees(made.antenna_sway_amplitude), 3) == 6.0 and made.antenna_frequency == 0.2
