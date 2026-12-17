"""Lines while handled: picked up, still held, tipped or shaken, put down. Varied, rate limited, live when fast enough."""
import types

import handling_watch
import pytest


@pytest.fixture(autouse=True)
def _own_flag(tmp_path, monkeypatch):
    monkeypatch.setattr(handling_watch, "FLAG", str(tmp_path / "handled-flag"))
    handling_watch.quiet(0.0, now=0.0)


def report(holding=False, fallen=False, motors_on=None):
    return types.SimpleNamespace(motion="carried" if holding else "resting", posture="upright", moving_fast=False, holding=holding,
                                 fallen=fallen, motors_on=not holding if motors_on is None else motors_on, ask_for_help=False)


class Rig:
    def __init__(self, tmp_path, pool=4, live=None, busy=False, speaking=False):
        self.t = 100.0
        self.said = []
        for event in ("carry", "held", "tipped", "down"):
            for n in range(1, pool + 1):
                (tmp_path / f"move-{event}-{n:02d}.wav").write_bytes(b"x")
        self.acts = handling_watch.HandlingActions(
            post=lambda path, *a, **k: None, play=self.said.append, log=lambda message: None, clips_dir="/bundled",
            home_dir=str(tmp_path), live=live, busy=lambda: busy, speaking=lambda: speaking,
            clock=lambda: self.t, run=lambda fn: fn())

    def names(self):
        return [path.split("/")[-1] for path in self.said]

    def step(self, seconds, holding):
        end = self.t + seconds
        while self.t < end:
            self.t += 0.5
            self.acts.apply(report(holding=holding), "enabled" if not holding else "disabled")


def kinds(names):
    return ["carry" if n.startswith(("line_carry", "move-carry")) else n.split("-")[1] for n in names]


def test_a_pickup_speaks_at_once_from_the_stored_lines_without_asking_home(tmp_path):
    asked = []
    rig = Rig(tmp_path, live=lambda event: asked.append(event))
    rig.step(0.5, True)
    assert kinds(rig.names()) == ["carry"]
    assert asked == []


def test_being_carried_then_put_down_says_a_held_line_and_a_down_line(tmp_path):
    rig = Rig(tmp_path)
    rig.step(10, True)
    rig.step(2, False)
    assert kinds(rig.names()) == ["carry", "held", "down"]


def test_a_long_carry_is_not_chatty(tmp_path):
    rig = Rig(tmp_path)
    rig.step(600, True)
    assert kinds(rig.names()) == ["carry", "held", "held", "held"]


def test_tipping_while_held_says_a_tipped_line_at_most_twice(tmp_path):
    rig = Rig(tmp_path)
    rig.step(1, True)
    for _ in range(100):
        rig.step(1, True)
        rig.acts.tipped()
    assert kinds(rig.names()).count("tipped") == 2


def test_tipping_on_the_table_says_nothing(tmp_path):
    rig = Rig(tmp_path)
    rig.acts.tipped()
    assert rig.names() == []


def test_lines_rotate_without_a_repeat(tmp_path):
    rig = Rig(tmp_path, pool=6)
    for _ in range(6):
        rig.step(40, False)
        rig.step(3, True)
        rig.step(1, False)
    downs = [n for n in rig.names() if n.startswith("move-down")]
    assert len(downs) == 6 and len(set(downs)) == 6


def test_a_live_line_is_played_when_home_answers(tmp_path):
    rig = Rig(tmp_path, live=lambda event: f"/tmp/move-{event}-live.wav")
    rig.step(10, True)
    rig.step(1, False)
    assert rig.names()[1:] == ["move-held-live.wav", "move-down-live.wav"]


def test_no_live_answer_falls_back_to_the_stored_line(tmp_path):
    rig = Rig(tmp_path, live=lambda event: None)
    rig.step(10, True)
    assert kinds(rig.names()) == ["carry", "held"]


def test_held_and_down_lines_do_not_talk_over_other_speech(tmp_path):
    rig = Rig(tmp_path, speaking=True)
    rig.step(10, True)
    rig.step(1, False)
    assert kinds(rig.names()) == ["carry"]


def test_without_a_synced_pool_only_the_bundled_pickup_line_is_said(tmp_path):
    rig = Rig(tmp_path, pool=0)
    rig.step(10, True)
    rig.step(1, False)
    assert len(rig.names()) == 1 and rig.names()[0] in handling_watch.CLIPS["carry"]


def test_only_a_sustained_big_tilt_or_shake_counts():
    reading = lambda ax, az, g=0.0: types.SimpleNamespace(accelerometer=(ax, 0.0, az), gyroscope=(g, 0.0, 0.0))
    hard = handling_watch.HardMove()
    assert not any(hard.update(reading(0.0, 9.8)) for _ in range(20))
    assert not hard.update(reading(9.8, 0.0))
    assert not hard.update(reading(0.0, 9.8))
    assert [hard.update(reading(9.8, 0.0)) for _ in range(6)].count(True) >= 1
    hard = handling_watch.HardMove()
    assert any(hard.update(reading(0.0, 9.8, g=4.0)) for _ in range(6))


def test_one_knock_is_not_a_hard_move():
    reading = lambda az, g=0.0: types.SimpleNamespace(accelerometer=(0.0, 0.0, az), gyroscope=(g, 0.0, 0.0))
    hard = handling_watch.HardMove()
    assert not hard.update(reading(18.0))
    assert not hard.update(reading(9.8, g=4.0))
    assert not hard.update(reading(9.8))


def test_a_fall_out_of_a_hand_says_no_put_down_line(tmp_path):
    rig = Rig(tmp_path)
    rig.step(5, True)
    rig.acts.apply(report(holding=False, fallen=True, motors_on=False), "disabled")
    assert "down" not in kinds(rig.names())
