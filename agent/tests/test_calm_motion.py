"""No violent spins: scanning is off by default, slow and narrow when on, and every free move is capped."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import home_body  # noqa: E402
import motion_gate  # noqa: E402


def test_the_wake_look_needs_asking_for_and_off_means_off(monkeypatch):
    monkeypatch.delenv("AGENT_SCAN", raising=False)
    assert home_body.scan_enabled() is True                            # looking for who spoke is on by default
    assert home_body.make_wake_scan(detector=object()) is None        # no wake scan
    monkeypatch.setenv("AGENT_SCAN", "0")
    assert home_body.scan_enabled() is False
    monkeypatch.setenv("AGENT_SCAN", "1")
    assert home_body.make_wake_scan(detector=object()) is not None
    assert home_body.make_wake_scan(detector=None) is None             # no face detector, no scan


def test_the_voice_scan_is_refused_when_scanning_is_off(monkeypatch):
    monkeypatch.setenv("AGENT_SCAN", "0")
    search = home_body.Search()
    assert search.begin(0.0, 100.0, None, "spoken to", scan_on=home_body.scan_enabled()) is None
    assert search.steps == []


def test_a_wake_scan_is_slow():
    assert home_body.SCAN_DEG_PER_S == 25.0
    assert home_body.step_seconds(0.0, 170.0) >= 6.5                   # one way across 170 degrees takes about 7 s


def test_a_free_move_is_capped_at_sixty_degrees_and_the_set_speed_on_average():
    yaw, pitch, seconds = home_body.capped_move(0.0, 0.0, 150.0, -8.0, 0.6)
    assert yaw == 60.0
    assert seconds >= 60.0 / home_body.FREE_MOVE_DEG_PER_S                                       # the soft start peaks at 1.5 times this, under the ceiling
    yaw, pitch, seconds = home_body.capped_move(20.0, 0.0, -100.0, 0.0, 0.6)
    assert yaw == -40.0 and seconds >= 60.0 / home_body.FREE_MOVE_DEG_PER_S
    yaw, pitch, seconds = home_body.capped_move(0.0, 0.0, 10.0, 0.0, 0.2)
    assert (yaw, pitch) == (10.0, 0.0) and seconds >= 10.0 / home_body.FREE_MOVE_DEG_PER_S       # small moves pass, never faster than the cap


def test_the_idle_recenter_is_slow_and_steps_until_it_is_home():
    center = home_body.Recenter(start=0.0)
    assert home_body.recenter_seconds(60.0) >= 3.0                     # 20 degrees a second at most
    first = center.update(25.0, None, (170.0, home_body.HOME_PITCH_DEG), False)
    assert first == (0.0, home_body.HOME_PITCH_DEG)
    second = center.update(30.0, None, (110.0, home_body.HOME_PITCH_DEG), False)
    assert second == (0.0, home_body.HOME_PITCH_DEG)                   # still far: it goes on, 60 degrees at a time
    center.update(35.0, None, (50.0, home_body.HOME_PITCH_DEG), False)
    assert center.update(40.0, None, (0.0, home_body.HOME_PITCH_DEG), False) is None


def test_a_big_turn_is_not_retargeted_while_it_is_under_way():
    assert home_body.turn_under_way(change=98.0, now=10.0, busy_until=12.0, clear=False) is True
    assert home_body.turn_under_way(change=98.0, now=13.0, busy_until=12.0, clear=False) is False
    assert home_body.turn_under_way(change=30.0, now=10.0, busy_until=12.0, clear=False) is False
    assert home_body.turn_under_way(change=98.0, now=10.0, busy_until=12.0, clear=True) is False   # a clear speaker may redirect
