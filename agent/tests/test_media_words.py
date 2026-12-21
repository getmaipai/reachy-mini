"""HUM-97: following reactions is off until Home turns it on, and never sends the robot's own voice."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import media_words


class Sender:
    def __init__(self):
        self.enabled, self.offers, self.answers = False, [], []

    def set_enabled(self, on):
        self.enabled = on

    def should_ask(self, now):
        return True

    def asked(self, listen, now):
        self.answers.append(listen)

    def answered(self, status, now):
        self.answers.append(status)

    def offer(self, samples, rate, now, robot_speaking=False):
        self.offers.append(robot_speaking)
        return None


class Home:
    def __init__(self, reply=(200, b'{"listen": true}')):
        self.reply, self.calls = reply, []

    def call(self, wav=None):
        self.calls.append(wav)
        return self.reply


@pytest.fixture(autouse=True)
def flags(tmp_path, monkeypatch):
    monkeypatch.setattr(media_words, "ON_FLAG", str(tmp_path / "on"))
    monkeypatch.setattr(media_words, "SPEAKING", str(tmp_path / "speaking"))


def words():
    w = media_words.Words(sender=Sender(), home=Home)
    w.home = Home()
    return w


def block(w):
    w.checked = 0.0
    w.block(np.zeros(1280, dtype=np.int16))


def test_off_does_nothing():
    w = words()
    block(w)
    assert w.sender.offers == [] and w.jobs.empty()


def test_on_asks_home_and_off_again_stops():
    w = words()
    media_words.set_enabled(True)
    block(w)
    assert w.sender.enabled and w.sender.offers == [False]
    w.run_one(w.jobs.get_nowait())
    assert w.home.calls == [None] and w.sender.answers == [True]
    media_words.set_enabled(False)
    block(w)
    assert not w.sender.enabled and len(w.sender.offers) == 1


def test_own_voice_is_marked():
    w = words()
    media_words.set_enabled(True)
    media_words.mark_speaking(5)
    block(w)
    assert w.sender.offers == [True]


def test_unreachable_home_means_no_listening():
    w = words()
    media_words.set_enabled(True)
    block(w)

    def fail(wav=None):
        raise OSError("down")

    w.home.call = fail
    w.run_one(w.jobs.get_nowait())
    assert w.sender.answers == [False]
