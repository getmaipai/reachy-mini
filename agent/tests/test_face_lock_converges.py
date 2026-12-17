"""A face lock must arrive and stop: no runaway in pitch, no target sent again that the head cannot reach, no rest at a limit.

Seen on the robot, 2026-12-16 19:52 UTC: the head settles about 9 degrees above what it is told, the speed ceiling took that
gap for another program's move and restarted from the measured pose on every tick, so the head climbed to -28 degrees while
the face lock asked for 25 degrees, again and again, every 3.5 seconds.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import home_body  # noqa: E402
import motion_gate  # noqa: E402

TICK = 1.0 / 60.0
SAG_DEG = 11.0          # the head rests this far above the pitch it is sent (about 9 measured; 11 leaves a margin)


def run_head(ceiling, clock, target, sent_pitch, seconds):
    """A head that settles SAG_DEG above what it was last sent; returns (last pitch sent, measured pitch)."""
    measured = sent_pitch - SAG_DEG
    for _ in range(int(seconds / TICK)):
        clock[0] += TICK
        sent_pitch = ceiling.step([0.0, target, 0.0], [0.0, measured, 0.0])[1]
        measured += 0.2 * ((sent_pitch - SAG_DEG) - measured)
    return sent_pitch, measured


def test_a_head_that_rests_above_its_target_still_reaches_the_pitch_it_is_sent():
    clock = [0.0]
    ceiling = motion_gate.SpeedCeiling(clock=lambda: clock[0], leads=home_body.CEILING_LEADS)
    sent, measured = run_head(ceiling, clock, -8.0, -8.0, 1.0)
    assert abs(sent - (-8.0)) <= 0.5                      # holding still does not drift
    sent, measured = run_head(ceiling, clock, 10.0, sent, 5.0)
    assert abs(sent - 10.0) <= 0.5                        # the target is reached, not chased for ever
    assert abs(measured - (10.0 - SAG_DEG)) <= 1.0
    assert measured > motion_gate.PITCH_MIN_DEG + 10.0    # and the head did not climb to its upper limit


def test_the_pitch_allowance_covers_the_sag_and_yaw_keeps_the_small_one():
    yaw, pitch, body = home_body.CEILING_LEADS
    assert pitch >= 2 * 9.0
    assert yaw == body == motion_gate.CEILING_LEAD_DEG <= 10.0
    assert max(home_body.CEILING_LEADS) < motion_gate.CEILING_REBASE_DEG


def test_a_face_lock_stops_asking_when_the_head_does_not_follow():
    stuck = (-32.0, -28.0)                                # where the head really is, and stays
    aim, moves = (-32.5, -21.0), 0
    for _ in range(40):                                   # the face stays low in the picture: nose down, again and again
        new = home_body.face_aim(aim, (0.0, 9.0), stuck)
        if new is None:
            continue
        moves += 1
        aim = new
        assert abs(aim[1] - stuck[1]) <= home_body.FACE_LEAD_DEG + 1e-6
    assert aim[1] < motion_gate.PITCH_MAX_DEG             # never pinned at the limit
    assert moves <= 3                                     # and the same target is not sent again


def test_a_face_lock_converges_on_a_head_that_rests_above_its_target():
    person, aim, moves = 5.0, (0.0, -8.0), []
    for _ in range(30):
        measured = (aim[0], aim[1] - 9.0)                 # the head has settled since the last move
        high = (person - measured[1]) / 18.0              # 18 degrees of pitch per unit of picture
        if abs(high) <= home_body.FACE_DEADBAND_Y:
            break
        new = home_body.face_aim(aim, (0.0, high * home_body.FACE_PITCH_DEG), measured)
        assert new is not None
        aim = new
        moves.append(aim[1])
    assert len(moves) <= 6
    assert abs((aim[1] - 9.0) - person) <= 18.0 * home_body.FACE_DEADBAND_Y + 1e-6
    assert motion_gate.PITCH_MIN_DEG < aim[1] < motion_gate.PITCH_MAX_DEG


def test_a_face_lock_step_inside_the_allowance_is_kept_whole():
    assert home_body.face_aim((10.0, -8.0), (-6.0, 4.0), (10.2, -16.0)) == (4.0, -4.0)


def test_the_move_line_shows_the_measured_pitch_beside_the_asked_one():
    line = home_body.move_log("face lock", -32.2, -32.5, 25.0, 2.7, now_pitch=-27.8)
    assert line == "move: face lock head -32.2 -> -32.5 deg, pitch -27.8 -> 25.0, 2.7 s"
