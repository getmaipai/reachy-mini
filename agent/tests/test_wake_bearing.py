"""The wake turn uses the direction heard while the wake word was said, not a read made after it."""
import asyncio
import math

import home_client
from wake_bearing import BearingHistory


def state(deg_right, speech, yaw=0.0):
    return {"doa": {"angle": math.pi / 2 + math.radians(deg_right), "speech_detected": speech}, "head_pose": {"yaw": yaw}}


def test_the_bearing_is_the_voice_during_the_word_not_the_noise_after_it():
    history = BearingHistory()
    for i in range(60):                         # three quiet seconds, a held value straight ahead
        history.note(i * 0.05, state(0, False))
    for i in range(20):                         # the word, one second, from 70 degrees to the right
        history.note(3.0 + i * 0.05, state(70 + (i % 3 - 1), True))
    heard_at = 4.05
    history.note(4.1, state(-40, False))        # something else sounds right after
    assert -75 <= history.at_wake(heard_at) <= -65


def test_a_held_value_is_not_a_direction():
    history = BearingHistory()
    for i in range(100):
        history.note(i * 0.05, state(30, False))
    assert history.at_wake(5.0) is None


def test_without_the_speech_flag_a_direction_that_moved_during_the_word_counts():
    history = BearingHistory()
    for i in range(60):
        history.note(i * 0.05, state(0, False))
    for i in range(20):
        history.note(3.0 + i * 0.05, state(-50, False))
    assert 45 <= history.at_wake(4.0) <= 55


def test_an_empty_or_broken_reading_is_ignored():
    history = BearingHistory()
    history.note(1.0, None)
    history.note(1.1, {"doa": None, "head_pose": {"yaw": 0.0}})
    history.note(1.2, {"doa": {"angle": "x"}, "head_pose": {"yaw": 0.0}})
    assert history.at_wake(1.3) is None


class Body(home_client.BodyFeatures):
    def __init__(self):
        super().__init__(enabled=True)
        self.turns = []

    def send_turn(self, target, now, clear=False, lock=False):
        self.turns.append((target, clear, lock))


def test_a_bearing_handed_over_with_the_wake_turns_the_head_without_asking_the_daemon(monkeypatch):
    monkeypatch.setattr(home_client, "_get_json", lambda *a, **k: (_ for _ in ()).throw(AssertionError("the daemon was asked")))
    body = Body()
    body.wake_bearing = -70.0
    asyncio.run(body.face_wake_voice())
    assert body.turns == [(-70.0, True, True)]
    assert body.wake_bearing is None            # used once


def test_an_empty_first_answer_is_asked_again(monkeypatch):
    answers = [None, None, {"angle": math.radians(150), "speech_detected": False}]

    def get(url, timeout=0.6):
        if "doa" in url:
            return answers.pop(0) if len(answers) > 1 else answers[0]
        return {"head_pose": {"yaw": 0.0}}

    monkeypatch.setattr(home_client, "_get_json", get)
    monkeypatch.setattr(home_client, "WAKE_RETRY_S", 0.01, raising=False)
    body = Body()
    asyncio.run(body.face_wake_voice())
    assert len(body.turns) == 1 and body.turns[0][0] < -30
