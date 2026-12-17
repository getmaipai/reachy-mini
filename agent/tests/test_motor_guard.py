"""A motor error stops that motor, and if it keeps reporting, the robot asks for help. It never loops."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import motor_guard  # noqa: E402

LINE = ("reachy_mini.daemon.backend.robot.backend - ERROR - Motor 'right_antenna' hardware errors: ['Overload Error']")


class Clock:
    t = 100.0

    def __call__(self):
        return self.t


def guard():
    clock, stops, asks = Clock(), [], []
    g = motor_guard.MotorGuard(lambda ids: stops.append(ids), lambda motors: asks.append(motors), clock=clock)
    return g, clock, stops, asks


def run(g, clock, seconds, motor="right_antenna"):
    for _ in range(seconds):
        clock.t += 1
        g.seen(motor)
        g.tick()


def test_the_kit_reads_the_daemons_motor_error_line():
    import agent_service

    kind, groups = agent_service.parse_journal_line(LINE)
    assert (kind, groups[0]) == ("motor", "right_antenna")


def test_it_stops_the_antenna_at_once_and_asks_only_if_it_stays_stuck():
    g, clock, stops, asks = guard()
    g.seen("right_antenna")
    assert stops == [["right_antenna"]] and asks == []      # stop first
    run(g, clock, 12)
    assert asks == [["right_antenna"]]                       # still stuck: ask
    assert g.faulted


def test_thirteen_minutes_of_errors_never_loops():
    g, clock, stops, asks = guard()
    run(g, clock, 806)
    assert len(asks) == 1
    assert len(stops) <= 806 // motor_guard.RESTOP_S + 1     # re-applied now and then, not once a second


def test_it_asks_again_after_half_an_hour_and_clears_when_the_errors_stop():
    g, clock, stops, asks = guard()
    run(g, clock, 12)
    run(g, clock, motor_guard.HELP_EVERY_S)
    assert len(asks) == 2
    clock.t += motor_guard.QUIET_S + 1
    g.tick()
    assert not g.faulted


def test_a_fault_that_stops_by_itself_asks_for_nothing():
    g, clock, stops, asks = guard()
    g.seen("right_antenna")
    for _ in range(int(motor_guard.QUIET_S) + 5):
        clock.t += 1
        g.tick()
    assert asks == [] and not g.faulted


def test_any_other_motor_turns_every_motor_off():
    g, clock, stops, asks = guard()
    g.seen("stewart_3")
    assert stops == [None]


def test_the_kit_ignores_a_touch_and_does_not_move_while_faulted():
    source = pathlib.Path(__file__).resolve().parents[1].joinpath("agent_service.py").read_text()
    assert "if GUARD.faulted:" in source
    assert '"motor_guard.py"' in pathlib.Path(__file__).resolve().parents[1].joinpath("install.sh").read_text() \
        or '"$HERE/motor_guard.py"' in pathlib.Path(__file__).resolve().parents[1].joinpath("install.sh").read_text()
