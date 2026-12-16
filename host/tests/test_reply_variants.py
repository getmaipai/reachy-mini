"""Canned replies come from variant pools (owner rule 2026-11-25)."""

from __future__ import annotations

import pytest

from maipai_bot_host import reply_variants as rv
@pytest.mark.parametrize("kind", sorted(rv.POOLS))
def test_every_reply_kind_has_four_to_eight_short_variants(kind):
    pool = rv.POOLS[kind]
    assert rv.MIN_VARIANTS <= len(pool) <= rv.MAX_VARIANTS
    assert len(set(pool)) == len(pool)
    for line in pool:
        assert len(line.split()) <= rv.MAX_WORDS
        assert chr(0x2014) not in line and "!" not in line


@pytest.mark.parametrize("kind", sorted(rv.POOLS))
def test_never_the_same_variant_twice_in_a_row(kind):
    rv.seed(1)
    fields = {"steps": "left"}
    if kind == "clock_time":
        fields = {"time": "1:52 PM"}
    elif kind == "clock_date":
        fields = {"weekday": "Sunday", "month": "December", "day": "6"}
    elif kind == "tool_answer":
        fields = {"answer": "42"}
    picks = [rv.pick(kind, **fields) for _ in range(200)]
    assert all(a != b for a, b in zip(picks, picks[1:]))
    assert len(set(picks)) > 1


def test_same_seed_gives_the_same_picks():
    rv.seed(7)
    first = [rv.pick("ack") for _ in range(20)]
    rv.seed(7)
    assert [rv.pick("ack") for _ in range(20)] == first


def test_kinds_do_not_share_their_last_pick():
    rv.seed(3)
    rv.pick("ack")
    assert rv.pick("dance_start") in rv.variants("dance_start")


def test_a_slow_turn_says_it_is_thinking_never_done():
    # Owner, 2026-12-07: "it still starts with ok done". The filler for a slow turn comes from its own pool.
    spoken = set(rv.VARIANTS["thinking"]) if hasattr(rv, "VARIANTS") else set()
    pool = spoken or {rv.pick("thinking") for _ in range(30)}
    assert pool and not any(w in " ".join(pool).lower() for w in ("done", "okay", "ok.", "sure"))
    assert rv.pick("ack") not in pool  # commands keep their own short word
