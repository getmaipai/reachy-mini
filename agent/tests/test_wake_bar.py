"""Three "Hey Reachy" wakes in a row that nobody follows with a word raise the wake bar (commons speech/wake.WakeBar)."""
import io
import sys
import time
import types

import pytest

import agent_service
import wake_listener


def kit():
    comp = agent_service.Companion.__new__(agent_service.Companion)
    comp.quiet_ready = True      # no chime
    comp.reply_window = None
    comp._sleep_home = lambda why, settle=0.3: None
    comp.home = None
    return comp


def woken(comp, why="wake word", heard=False):
    comp.note_wake(why)
    comp.home_hearing()
    if heard:
        comp.reply_answered()
    comp._quiet("quiet")


def test_a_wake_with_no_words_is_a_silent_one():
    comp = kit()
    woken(comp)
    assert [kind for kind, _at in comp.wake_history] == ["s"]


def test_words_after_the_wake_clear_it():
    comp = kit()
    woken(comp, heard=True)
    assert [kind for kind, _at in comp.wake_history] == ["h"]


def test_only_the_wake_word_counts():
    comp = kit()
    woken(comp, why="antenna touch")
    assert list(comp.wake_history) == []


def test_a_wake_home_never_heard_is_not_counted():
    comp = kit()
    comp.note_wake("wake word")          # Home did not answer: no HEARING
    comp._quiet("quiet")
    assert list(comp.wake_history) == []


def run_listener(monkeypatch, capsys, score, history):
    class Detector:
        embs = None

        def __init__(self, models):
            pass

        def feed(self, block):
            return score

        def reset(self):
            pass

    opened = []

    def open_mic(*args):
        if opened:
            raise SystemExit(0)
        opened.append(1)
        rec = types.SimpleNamespace(stdout=io.BytesIO(b""), terminate=lambda: None)
        return rec, bytes(wake_listener.FRAME * 2)

    monkeypatch.setattr(wake_listener, "Detector", Detector)
    monkeypatch.setattr(wake_listener, "open_mic", open_mic)
    monkeypatch.setattr(wake_listener.os.path, "exists", lambda path: True)
    monkeypatch.setattr(wake_listener.signal, "signal", lambda *a: None)
    monkeypatch.setattr(sys, "argv", ["wake_listener.py", "--models", "m", "--threshold", "0.7"] + history)
    with pytest.raises(SystemExit):
        wake_listener.main()
    return capsys.readouterr().out


def test_the_listener_raises_its_bar_after_three_silent_wakes(monkeypatch, capsys):
    at = time.monotonic()
    silent = ["--wake-history", ",".join(f"s:{at - n:.1f}" for n in (30, 20, 10))]
    assert "WAKE 0.72" not in run_listener(monkeypatch, capsys, 0.72, silent)
    assert "WAKE 0.76" in run_listener(monkeypatch, capsys, 0.76, silent)


def test_without_history_the_configured_threshold_stands(monkeypatch, capsys):
    assert "WAKE 0.72" in run_listener(monkeypatch, capsys, 0.72, [])
