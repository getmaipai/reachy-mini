"""The owner's test of 2026-12-28: a quiet wake turned to a held, stale direction and locked there, then swept the wrong way and ended facing front."""
import asyncio
import json
import math
import random

import home_body
import home_client


class FakeProc:
    def poll(self):
        return None


class Body(home_client.BodyFeatures):
    def __init__(self):
        super().__init__(enabled=True)
        self.turns = []
        self.proc = FakeProc()

    def send_turn(self, target, now, clear=False, lock=False):
        self.turns.append((round(target), lock))


def sent(body):
    return [json.loads(line) for line in list(body.lines.queue)]


def test_a_quiet_wake_does_not_move_the_head(monkeypatch):
    async def read(*_a):
        raise AssertionError("a quiet wake must not read a direction")
    monkeypatch.setattr(home_client, "_get_json", read)
    body = Body()
    body.quiet_wake, body.wake_bearing = True, 50.0
    asyncio.run(body.face_wake_voice())
    assert body.turns == []


def test_the_direction_of_the_words_is_used_when_home_answers():
    body = Body()
    body.quiet_wake, body.wake_bearing = True, 50.0
    asyncio.run(body.face_wake_voice())
    body.state("speaking", now=100.0)
    assert body.turns == [(50, True)]


def test_a_search_asked_with_no_direction_starts_toward_the_words():
    body = Body()
    body.quiet_wake, body.wake_bearing = True, 50.0
    asyncio.run(body.face_wake_voice())
    body.state("thinking", now=100.0)
    assert {"command": "scan", "yaw": 50.0} in sent(body)


def test_a_search_looks_at_the_voice_first_and_ends_back_on_it():
    search = home_body.Search(rng=random.Random(3))
    assert search.start(-11.0, 100.0, voice_yaw=50.0)
    yaws = []
    while search.steps:
        yaws.append(search.next(None)[0])
    assert yaws[0] == 50.0 and yaws[-1] == 50.0, yaws


def test_a_new_voice_turn_drops_the_search():
    search = home_body.Search(rng=random.Random(3))
    search.start(0.0, 100.0)
    search.drop()
    assert search.steps == [] and search.next(None) is None
