"""Talk timing step 3: Home's cue message reaches the body helper, and the motion loop performs it without fighting its other moves."""
import asyncio
import json
import math
import sys
import time

import pytest

import home_body

from test_turn_to import FakeProc, run_main


def wait_for(check, seconds=5.0):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(0.01)
    return check()


def rolled(manager):
    """The queued moves whose target pose carries a head tilt. The fake pose is (x, y, z, roll, pitch, yaw)."""
    return [move for move in manager.moves if move.target_head_pose[3] != 0]


# ---------------------------------------------------------------- client side


class Messages:
    def __init__(self, items):
        self.items = [json.dumps(item) for item in items]

    def __aiter__(self):
        return self

    async def __anext__(self):
        if not self.items:
            raise StopAsyncIteration
        return self.items.pop(0)


def listen(items):
    import home_client

    voice = home_client.HomeVoice()
    voice.body = home_client.BodyFeatures(enabled=True)
    voice.body.proc = FakeProc()
    asyncio.run(voice._listen(Messages(items), home_client.Player(), home_client.IdleClock(0)))
    return voice, [json.loads(line) for line in voice.body.lines.queue]


def test_a_cue_from_home_goes_to_the_body_helper_with_its_bearing():
    _, lines = listen([{"type": "cue", "cue": "offer", "bearing_rad": 0.5},
                       {"type": "cue", "cue": "notice", "bearing_rad": -1.25},
                       {"type": "cue", "cue": "relax"}])
    assert lines == [{"command": "cue", "cue": "offer", "bearing_rad": 0.5},
                     {"command": "cue", "cue": "notice", "bearing_rad": -1.25},
                     {"command": "cue", "cue": "relax"}]


def test_an_unknown_cue_or_a_broken_bearing_is_not_passed_on():
    _, lines = listen([{"type": "cue", "cue": "wave", "bearing_rad": 0.5},
                       {"type": "cue"},
                       {"type": "cue", "cue": "offer", "bearing_rad": "left"},
                       {"type": "cue", "cue": "notice", "bearing_rad": float("nan")}])
    assert lines == [{"command": "cue", "cue": "offer"}, {"command": "cue", "cue": "notice"}]


def test_direction_readings_taken_while_a_cue_moves_the_head_do_not_count():
    import home_client

    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    body.note_direction(99.0, 10.0)
    assert body.cue("offer", 0.5, 100.0) is True
    assert body.turn_samples == []
    assert body.turning_until == pytest.approx(100.0 + home_client.CUE_SETTLE_S)
    body.note_direction(101.0, 30.0)
    assert body.turn_samples == []
    assert home_client.CUE_SETTLE_S >= 3.0


def test_no_cue_is_sent_when_the_body_helper_is_not_running():
    import home_client

    body = home_client.BodyFeatures(enabled=True)
    assert body.cue("offer", 0.5, 100.0) is False
    assert list(body.lines.queue) == []


# ---------------------------------------------------------------- body side


def start(monkeypatch, capsys=None):
    holder = {}
    run_main(monkeypatch, [json.dumps({"command": "listening"})], holder)
    manager = holder["manager"]
    assert manager is not None
    time.sleep(0.2)
    assert manager.moves == []
    return manager, sys.stdin


def test_offer_turns_toward_the_voice_then_tilts_the_head(monkeypatch, capsys):
    import home_gestures

    manager, stdin = start(monkeypatch)
    stdin.lines.append(json.dumps({"command": "cue", "cue": "offer", "bearing_rad": math.pi / 4}))
    assert wait_for(lambda: len(manager.moves) >= 2)
    turn = manager.moves[0]
    assert turn.target_head_pose == pytest.approx((0, 0, 0, 0, 0, 45.0))        # the turn is the body helper's own move
    assert rolled(manager) == []
    assert wait_for(lambda: len(rolled(manager)) >= 2, 3.0)                     # the tilt and its hold
    tilt = rolled(manager)[0]
    assert tilt.target_head_pose == pytest.approx((0, 0, 0, home_gestures.OFFER_TILT_DEG, 0, 45.0))
    assert "cue: offer started" in capsys.readouterr().err


def test_an_offer_nobody_takes_levels_the_head_and_looks_back(monkeypatch):
    manager, stdin = start(monkeypatch)
    stdin.lines.append(json.dumps({"command": "cue", "cue": "offer", "bearing_rad": math.pi / 4}))
    assert wait_for(lambda: len(rolled(manager)) >= 2, 3.0)
    count = len(manager.moves)
    assert wait_for(lambda: len(manager.moves) > count, 4.0)                    # after the 2 second hold
    back = manager.moves[count]
    assert back.target_head_pose == pytest.approx((0, 0, 0, 0, 0, 0.0))


def test_relax_levels_the_head_at_once_and_stays_on_the_person(monkeypatch):
    manager, stdin = start(monkeypatch)
    stdin.lines.append(json.dumps({"command": "cue", "cue": "offer", "bearing_rad": math.pi / 4}))
    assert wait_for(lambda: len(rolled(manager)) >= 2, 3.0)
    count = len(manager.moves)
    stdin.lines.append(json.dumps({"command": "cue", "cue": "relax"}))
    assert wait_for(lambda: len(manager.moves) > count, 1.0)                    # well before the hold would end
    assert manager.moves[count].target_head_pose == pytest.approx((0, 0, 0, 0, 0, 45.0))
    time.sleep(2.6)
    assert all(move.target_head_pose[5] == pytest.approx(45.0) for move in manager.moves[count:])   # it never looks away


def test_notice_glances_with_the_head_only_and_comes_back(monkeypatch, capsys):
    manager, stdin = start(monkeypatch)
    stdin.lines.append(json.dumps({"command": "cue", "cue": "notice", "bearing_rad": math.pi / 2 - math.radians(40.0)}))
    assert wait_for(lambda: len(manager.moves) >= 2)
    glance, hold = manager.moves[:2]
    assert glance.target_head_pose == pytest.approx((0, 0, 0, 0, 0, 40.0))
    assert glance.start_body_yaw == glance.target_body_yaw == pytest.approx(0.0)     # the body stays put
    assert hold.duration == float("inf")
    assert wait_for(lambda: len(manager.moves) > 2, 3.0)
    assert manager.moves[2].target_head_pose == pytest.approx((0, 0, 0, 0, 0, 0.0))
    assert "cue: notice started" in capsys.readouterr().err


def test_no_cue_while_the_robot_is_speaking(monkeypatch, capsys):
    manager, stdin = start(monkeypatch)
    stdin.lines.append(json.dumps({"command": "speak"}))
    stdin.lines.append(json.dumps({"command": "cue", "cue": "offer", "bearing_rad": math.pi / 4}))
    assert wait_for(lambda: "cue: offer skipped (speaking)" in capsys.readouterr().err, 2.0)
    assert manager.moves == []


def test_a_turn_toward_a_voice_ends_a_cue(monkeypatch):
    manager, stdin = start(monkeypatch)
    stdin.lines.append(json.dumps({"command": "cue", "cue": "offer", "bearing_rad": math.pi / 4}))
    assert wait_for(lambda: len(manager.moves) >= 2)
    stdin.lines.append(json.dumps({"command": "turn_to", "yaw": -60.0}))
    assert wait_for(lambda: len(manager.moves) >= 4)
    time.sleep(3.2)                                                             # past the tilt and the look back
    assert rolled(manager) == []
    assert manager.moves[3].target_head_pose == pytest.approx((0, 0, 0, 0, home_body.HOME_PITCH_DEG, -60.0))   # no face held: it looks slightly up, at a seated adult's eyes
    assert all(move.target_head_pose[5] == pytest.approx(-60.0) for move in manager.moves[2:])   # nothing pulls it back


def test_a_broken_cue_is_logged_and_nothing_moves(monkeypatch, capsys):
    manager, stdin = start(monkeypatch)
    stdin.lines.append(json.dumps({"command": "cue", "cue": "wave"}))
    assert wait_for(lambda: "cue: wave skipped (unknown cue)" in capsys.readouterr().err, 2.0)
    assert manager.moves == []
