"""Offline behavior checks for the Reachy supervisor's work scheduling."""
import threading

import agent_service
from test_home_notify import companion


def test_plan_f3_busy_worker_keeps_wake_until_release():
    comp = companion()
    entered, release, woke = threading.Event(), threading.Event(), threading.Event()
    comp.home.wake = lambda *a: woke.set()

    def hold():
        entered.set()
        release.wait(2)

    comp._run(hold)
    worker = comp.busy
    try:
        assert entered.wait(1)
        assert comp._run(comp._wake_and_chat, "wake word")
        assert not woke.is_set()
    finally:
        release.set()
        worker.join(2)
    assert woke.is_set()


def test_plan_f3_stock_check_does_not_occupy_wake_worker(monkeypatch):
    comp = companion()
    entered, release, woke = threading.Event(), threading.Event(), threading.Event()
    comp.home.wake = lambda *a: woke.set()
    monkeypatch.setattr(agent_service.STOCK_GUARD, "due", lambda: True)
    monkeypatch.setattr(agent_service.STOCK_GUARD, "tick", lambda: (entered.set(), release.wait(2)))
    try:
        comp.stock_tick()
        assert entered.wait(1)
        comp._run(comp._wake_and_chat, "wake word")
        assert woke.wait(1)
    finally:
        release.set()
        if getattr(comp, "stock_worker", None):
            comp.stock_worker.join(2)
        if comp.busy:
            comp.busy.join(2)


def test_plan_f3_the_same_event_from_two_sources_wakes_once():
    comp = companion()
    entered, release, wakes = threading.Event(), threading.Event(), []

    def wake():
        wakes.append(1)
        entered.set()
        release.wait(2)

    comp._run(wake)
    worker = comp.busy
    try:
        assert entered.wait(1)
        comp._run(wake)
    finally:
        release.set()
        worker.join(2)
    assert wakes == [1]
