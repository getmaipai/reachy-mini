"""Someone speaks to her and no face is in view: she looks for them as a person would (owner, 2026-12-16)."""
import random

import home_body
import home_client
import motion_gate
from test_scan_recenter import FakeProc, lines


def walk(search):
    steps = []
    while (step := search.next(None)) is not None:
        steps.append(step[0])
    return steps


def test_she_looks_a_little_toward_the_voice_then_wider_then_behind_and_comes_back():
    for seed in range(50):
        search = home_body.Search(rng=random.Random(seed))
        assert search.begin(0.0, 100.0, None, "x", voice_yaw=-10.0)
        yaws = walk(search)
        assert -32 <= yaws[0] <= -16                              # a small look, on the voice's side
        assert yaws[1] < yaws[0] and min(yaws) <= -145            # then wider, then behind that shoulder
        assert yaws[-1] == 0.0
        assert max(abs(y) for y in yaws) <= motion_gate.YAW_LIMIT_DEG
        assert all(abs(b - a) <= home_body.FREE_MOVE_MAX_DEG for a, b in zip([0.0] + yaws, yaws))
    assert home_body.LOOK_DEG_PER_S * 1.5 <= motion_gate.CEILING_DEG_PER_S


def test_the_looks_are_not_the_same_every_time():
    plans = set()
    for seed in range(20):
        search = home_body.Search(rng=random.Random(seed))
        search.begin(0.0, 100.0, None, "x")
        plans.add(tuple(walk(search)))
    assert len(plans) > 15


def test_out_of_time_she_goes_back_to_rest_in_small_moves():
    search = home_body.Search(rng=random.Random(1))
    search.begin(0.0, 100.0, None, "x", voice_yaw=30.0)
    for _ in range(3):
        last = search.next(None, 101.0)[0]
    home = []
    while (step := search.next(None, 111.0)) is not None:
        home.append(step[0])
    assert home[-1] == 0.0 and all(abs(b - a) <= home_body.FREE_MOVE_MAX_DEG for a, b in zip([last] + home, home))


def test_once_in_thirty_seconds_and_not_with_a_face_just_in_view():
    search = home_body.Search()
    assert search.begin(0.0, 100.0, None, "x", face_seen_at=99.0) is None      # they were there a second ago
    assert search.begin(0.0, 100.0, None, "x", face_seen_at=90.0)
    search.steps = []
    assert search.begin(0.0, 129.0, None, "x") is None
    assert search.begin(0.0, 131.0, None, "x")


def test_it_is_on_unless_switched_off_and_waking_stays_still(monkeypatch):
    monkeypatch.delenv("AGENT_SCAN", raising=False)
    assert home_body.scan_enabled() is True
    assert home_body.make_wake_scan(object()) is None
    monkeypatch.setenv("AGENT_SCAN", "0")
    assert home_body.scan_enabled() is False


def test_words_meant_for_her_ask_for_a_look_even_when_the_voice_is_in_front():
    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    for i in range(3):
        body.note_direction(99.5 + i * 0.1, 30.0)
    body.state("thinking", now=100.0)
    asked = [row for row in lines(body) if row.get("command") == "scan"]
    assert len(asked) == 1 and abs(asked[0]["yaw"] - 30.0) < 1
