"""A turn is shaped like something alive turning, stays under the governor, and never jumps; the idle breathing is Pollen's."""
import math

import pytest

import humane_move as hm


def run(turn, dt=0.01):
    n = int(turn.seconds / dt) + 2
    return [(i * dt, *turn.at(i * dt)) for i in range(n)]


def rates(rows, col, dt=0.01):
    return [(b[col] - a[col]) / dt for a, b in zip(rows, rows[1:])]


@pytest.mark.parametrize("deg", [20, 45, 90, 170, -60])
def test_the_head_leads_the_body_and_both_end_facing_the_same_way(deg):
    turn = hm.Turn(0, deg, -8, -8, 0, deg)
    rows = run(turn)
    lead = [abs(r[1] - r[4]) for r in rows]
    half = rows[len(rows) // 2]
    assert abs(half[1]) > abs(half[4]) + 2          # mid-turn the head is ahead of the body
    assert max(lead) <= hm.NECK_LEAD_MAX_DEG + 1e-6
    assert rows[-1][1] == pytest.approx(deg) and rows[-1][4] == pytest.approx(deg)
    arrive_head = next(r[0] for r in rows if abs(r[1] - deg) < 0.5)
    arrive_body = next(r[0] for r in rows if abs(r[4] - deg) < 0.5)
    assert arrive_head < arrive_body                # the head gets there first, the body settles after


@pytest.mark.parametrize("deg", [10, 45, 90, 170])
def test_no_part_of_a_planned_turn_reaches_the_governor_and_nothing_jumps(deg):
    turn = hm.Turn(0, deg, -8, 5, 0, deg)
    rows = run(turn)
    for col in (1, 2, 4):
        speed = rates(rows, col)
        assert max(abs(v) for v in speed) <= hm.PLAN_PEAK_DEG_S * 1.02
        accel = [(b - a) / 0.01 for a, b in zip(speed, speed[1:])]
        assert max(abs(a) for a in accel) < 700.0   # the governor's own acceleration limit
        assert abs(speed[0]) < 1.0 and abs(speed[-1]) < 1.0      # from rest to rest


def test_a_turn_has_a_dip_a_lean_and_trailing_antennas_that_all_come_back():
    turn = hm.Turn(0, 60, -8, -8, 0, 60)
    rows = run(turn)
    assert max(r[2] for r in rows) > -8 + 1.5       # the head dips mid-turn (pitch down is positive)
    assert max(r[3] for r in rows) > 1.5            # it leans into the turn
    assert min(r[5] for r in rows) < -5             # the antennas trail behind
    assert max(r[5] for r in rows) > 1              # and swing a little past rest as the body settles
    end = rows[-1]
    assert end[2] == pytest.approx(-8, abs=0.01) and end[3] == pytest.approx(0, abs=0.01) and end[5] == pytest.approx(0, abs=0.01)


def test_a_small_correction_is_plain_so_a_face_lock_does_not_bob():
    turn = hm.Turn(10, 13, -8, -6, 10, 13)
    rows = run(turn)
    assert all(abs(r[3]) < 1e-9 and abs(r[5]) < 1e-9 for r in rows)
    assert max(r[2] for r in rows) <= -6 + 1e-6


def test_a_new_target_while_moving_carries_the_speed_on():
    first = hm.Turn(0, 40, 0, 0, 0, 40)
    t = 0.45 * first.head_s
    here, speed = first.at(t)[0], first.head_speed(t)
    assert speed > 10
    second = hm.Turn(here, 48, 0, 0, first.at(t)[3], 48, speed0=speed)
    start = (second.at(0.01)[0] - second.at(0.0)[0]) / 0.01
    assert start == pytest.approx(speed, rel=0.1)   # no stop and start at the join
    rows = run(second)
    assert min(rates(rows, 1)) > -0.5               # and it never goes backwards
    assert rows[-1][1] == pytest.approx(48)


def test_the_breathing_is_pollens_with_calm_antennas_and_eases_in_and_out():
    breath = hm.Breath()
    lifts, sways = [], []
    for i in range(3000):                           # one minute at 50 Hz
        lift, sway = breath.at(i * 0.02)
        lifts.append(lift)
        sways.append(sway)
    assert max(lifts) == pytest.approx(0.005, rel=0.02) and min(lifts) == pytest.approx(-0.005, rel=0.02)
    assert math.degrees(max(sways)) == pytest.approx(6, rel=0.02)
    assert abs(lifts[1] - lifts[0]) < 1e-5 and abs(sways[1] - sways[0]) < 1e-4     # no jump as it starts
    crossings = sum(1 for a, b in zip(lifts, lifts[1:]) if a < 0 <= b)
    assert 5 <= crossings <= 7                      # six breaths a minute
    for i in range(3000, 3200):                     # told to rest (an empty room): it fades out within about a second
        lift, sway = breath.at(i * 0.02, alive=False)
    assert abs(lift) < 1e-6 and abs(sway) < 1e-6


def test_a_new_target_at_the_very_end_of_a_turn_does_not_crawl():
    """On the robot (2026-12-20) a turn asked while the last one was all but still was planned at 683 s: the body crept and never arrived."""
    for speed in (0.05, 0.5, 3.0, 20.0, 45.0, 90.0):
        turn = hm.Turn(-65.8, 24.0, 0, 0, -65.8, 24.0, speed0=speed)
        fresh = hm.Turn(-65.8, 24.0, 0, 0, -65.8, 24.0)
        assert turn.seconds <= fresh.seconds * 1.2, (speed, turn.seconds, fresh.seconds)
        assert abs(turn.at(turn.seconds)[0] - 24.0) < 0.01
        peak = max(abs(turn.head_speed(i * turn.head_s / 500)) for i in range(500))
        assert peak <= max(hm.PLAN_PEAK_DEG_S, speed) * 1.05, (speed, peak)


def test_tired_breathing_is_slower_and_deeper_and_nothing_jumps():
    breath = hm.Breath()
    lifts = [breath.at(i * 0.02)[0] for i in range(500)]
    lifts += [breath.at(i * 0.02, tired=1.0)[0] for i in range(500, 4000)]
    assert breath.tired == pytest.approx(1.0)
    assert max(lifts[1000:]) == pytest.approx(0.007, rel=0.03)
    assert max(abs(b - a) for a, b in zip(lifts, lifts[1:])) < 1.5e-4        # no jump as it tires
    crossings = sum(1 for a, b in zip(lifts[1000:], lifts[1001:]) if a < 0 <= b)
    assert 3 <= crossings <= 5                                                # about four breaths in 60 s, not six
