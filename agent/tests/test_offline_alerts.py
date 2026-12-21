"""Home is away: the robot says a low battery itself, once, after the voltage has held, never over a person."""
import offline_alerts


def run(rule, seconds, volts, state="battery", offline=True, free=True, start=0.0, step=10.0):
    said = []
    t = start
    while t <= start + seconds:
        line = rule.update(t, {"volts": volts, "state": state}, offline, free)
        if line:
            said.append((t, line))
        t += step
    return said


def test_low_is_said_once_after_two_minutes():
    assert run(offline_alerts.Battery(), 600, 6.1) == [(120.0, "battery.low")]


def test_urgent_is_said_after_thirty_seconds_and_covers_low():
    assert run(offline_alerts.Battery(), 600, 6.0) == [(30.0, "battery.urgent")]


def test_low_then_urgent_are_two_tellings():
    rule = offline_alerts.Battery()
    assert run(rule, 200, 6.1) == [(120.0, "battery.low")]
    assert run(rule, 200, 6.0, start=210) == [(240.0, "battery.urgent")]


def test_a_dip_that_does_not_hold_says_nothing():
    rule = offline_alerts.Battery()
    assert run(rule, 100, 6.1) == []
    assert run(rule, 100, 6.3, start=110) == []
    assert run(rule, 100, 6.1, start=220) == []


def test_plugging_in_clears_it():
    rule = offline_alerts.Battery()
    run(rule, 200, 6.1)
    run(rule, 20, 7.3, state="plugged", start=210)
    assert run(rule, 200, 6.1, start=240) == [(360.0, "battery.low")]


def test_nothing_is_said_while_home_answers_or_someone_is_talking():
    rule = offline_alerts.Battery()
    assert run(rule, 300, 6.1, offline=False) == []
    assert run(rule, 100, 6.1, free=False, start=310) == []
    assert run(rule, 100, 6.1, start=420) == [(420.0, "battery.low")]


def test_a_gap_in_the_readings_starts_the_hold_again():
    rule = offline_alerts.Battery()
    run(rule, 100, 6.1)
    assert rule.update(300.0, {"volts": 6.1, "state": "battery"}, True, True) is None
    assert rule.update(310.0, None, True, True) is None
