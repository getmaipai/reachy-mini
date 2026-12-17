"""In Home mode Pollen's chat app must never run beside Home: stop it, and ask for help if it keeps coming back."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import motor_guard  # noqa: E402

AGENT_DIR = pathlib.Path(__file__).resolve().parents[1]


class Clock:
    t = 100.0

    def __call__(self):
        return self.t


def guard(state):
    clock, stops, asks = Clock(), [], []
    g = motor_guard.StockAppGuard(lambda: state["now"], lambda: stops.append(clock.t), lambda: asks.append(clock.t), clock=clock)
    return g, clock, stops, asks


def run(g, clock, seconds):
    for _ in range(seconds):
        clock.t += 1
        if g.due():
            g.tick()


def test_a_running_chat_app_is_stopped_at_once_and_a_quiet_robot_is_left_alone():
    state = {"now": "running"}
    g, clock, stops, asks = guard(state)
    assert g.due()
    g.tick()
    assert len(stops) == 1
    state["now"] = None
    run(g, clock, 60)
    assert len(stops) == 1 and asks == []


def test_it_keeps_stopping_it_but_asks_only_once_when_it_keeps_coming_back():
    state = {"now": "running"}
    g, clock, stops, asks = guard(state)
    run(g, clock, 600)
    assert len(asks) == 1
    assert len(stops) <= motor_guard.StockAppGuard.TRIES + 600 // motor_guard.StockAppGuard.RETRY_S


def test_a_starting_app_counts_as_running():
    state = {"now": "starting"}
    g, clock, stops, asks = guard(state)
    g.tick()
    assert len(stops) == 1


def test_the_kit_stops_the_chat_app_on_any_start_in_home_mode_and_checks_it_while_awake():
    source = (AGENT_DIR / "agent_service.py").read_text()
    assert "STOCK_GUARD = StockAppGuard(" in source
    assert "STOCK_GUARD.due()" in source
    assert 'kind == "appstart"' in source and "stop_stock_app" in source


def test_fast_check_interval_cancels_an_antenna_started_chat_app_within_a_second():
    assert motor_guard.StockAppGuard.CHECK_S <= 1.0
