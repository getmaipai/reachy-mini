"""A short loud sound at rest (a clap, a door) is logged as a would-be startle; nothing moves. Off unless AGENT_REST_SOUND_LOG=1."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402

import agent_service  # noqa: E402
import overheard_keeper  # noqa: E402
from maipai_bot_host.presence import wake_stats  # noqa: E402
from test_home_notify import companion  # noqa: E402

LOG = []


def blocks(bursts, voiced, rows):
    """Feed rows of (loud?) flags through Voiced-like flags; returns the lengths and shorts reported."""
    out = []
    for loud in rows:
        length = bursts.feed(voiced(np.full(1280, 4000 if loud else 50, dtype=np.int16)))
        out.append((length, bursts.short))
        if bursts.short is not None:
            bursts.short = None
    return out


def test_a_clap_is_a_short_burst_the_listener_can_report():
    bursts, voiced = wake_stats.Bursts(), overheard_keeper.Voiced()
    rows = blocks(bursts, voiced, [False] * 3 + [True] + [False] * 8)
    shorts = [s for _, s in rows if s is not None]
    assert len(shorts) == 1 and 0.0 < shorts[0] < wake_stats.Bursts.MIN_BURST_S
    assert all(length is None for length, _ in rows)            # the existing BURST line is unchanged: not for a clap
    assert voiced.rms >= 0.0


def test_talk_is_still_a_burst_not_a_short():
    bursts, voiced = wake_stats.Bursts(), overheard_keeper.Voiced()
    rows = blocks(bursts, voiced, [True] * 12 + [False] * 8)
    assert any(length is not None for length, _ in rows) and all(s is None for _, s in rows)


def setup(monkeypatch, on=True, active=False, asleep=False):
    LOG.clear()
    monkeypatch.setattr(agent_service, "log", LOG.append)
    monkeypatch.setitem(agent_service.AGENT_STATE, "asleep", asleep)
    monkeypatch.setattr(agent_service, "REST_SOUND_LOG", on)
    c = companion()
    c.home.active = active
    c.rest_sound_at = None
    return c


def test_off_by_default_nothing_is_logged(monkeypatch):
    c = setup(monkeypatch, on=False)
    c.rest_sound("SHORT 0.40 5200.0", 100.0)
    assert LOG == []


def test_a_short_sound_at_rest_logs_one_would_be_startle_with_its_level(monkeypatch):
    c = setup(monkeypatch)
    c.rest_sound("SHORT 0.40 5200.0", 100.0)
    assert LOG == ["rest sound: short burst 0.40 s, peak 5200, would startle (log only, nothing moved)"]


def test_one_line_per_five_seconds(monkeypatch):
    c = setup(monkeypatch)
    c.rest_sound("SHORT 0.40 5200.0", 100.0)
    c.rest_sound("SHORT 0.30 4000.0", 103.0)
    c.rest_sound("SHORT 0.30 4000.0", 105.5)
    assert len(LOG) == 2


def test_in_a_session_or_asleep_or_malformed_logs_nothing(monkeypatch):
    for kw in ({"active": True}, {"asleep": True}):
        c = setup(monkeypatch, **kw)
        c.rest_sound("SHORT 0.40 5200.0", 100.0)
        assert LOG == []
    c = setup(monkeypatch)
    for bad in ("SHORT", "SHORT x y", "SHORT 0.4 nan"):
        c.rest_sound(bad, 100.0)
    assert LOG == []
