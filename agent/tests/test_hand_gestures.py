"""HUM-95: hand frames go out only while the setting is on, and only a wave or an open palm does anything."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import hand_gestures
from maipai_bot_host.presence.hand_gestures import HandGestureDetector

HAND = [[0.5, 0.9]] + [[0.3 + 0.02 * i, 0.5] for i in range(20)]


def feed(replies, on=True, eligible=True):
    sent, seen, now = [], [], [0.0]
    f = hand_gestures.HandFeed(lambda: b"jpeg", lambda jpeg: sent.append(jpeg) or replies, HandGestureDetector(),
                               seen.append, lambda: eligible, clock=lambda: now[0])
    f.step(on)
    return f, sent, now


def test_off_or_nobody_there_sends_nothing():
    assert feed((200, {"hands": []}), on=False)[1] == []
    assert feed((200, {"hands": []}), eligible=False)[1] == []


def test_a_refusal_stops_sending_for_a_while():
    f, sent, now = feed((403, {}))
    f.step(True)
    assert len(sent) == 1
    now[0] = hand_gestures.OFF_S
    f.step(True)
    assert len(sent) == 2
    f, sent, now = feed((503, {"code": "not_installed"}))
    now[0] = hand_gestures.OFF_S
    f.step(True)
    assert len(sent) == 1


def test_the_hubs_reply_shape_is_what_the_shared_detector_takes():
    f, sent, now = feed((200, {"hands": [{"points": HAND, "score": 0.9}]}))
    for _ in range(12):
        now[0] += 0.25
        f.step(True)
    assert len(sent) == 13


def test_the_greeting_tilts_and_comes_back_and_waits_its_turn():
    import home_gestures

    runner = home_gestures.CueRunner()
    assert runner.greet((10.0, 0.0), 100.0, blocked="speaking") == "speaking"
    assert runner.greet((10.0, 0.0), 100.0) is None
    assert [step[1][3] for step in runner.steps] == [12.0, 0.0]
    assert runner.greet((10.0, 0.0), 100.1) == "busy"
