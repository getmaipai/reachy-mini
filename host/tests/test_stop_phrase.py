"""Stop phrase matching over a transcript: the closed list and the unmute phrase."""

from __future__ import annotations

import pytest

from maipai_body.bodies.reachy_mini.stop_phrase import (
    STOP_PHRASES,
    UNMUTE_PHRASE,
    StopResult,
    classify_stop,
    is_unmute,
)


@pytest.mark.parametrize(
    ("text", "phrase"),
    [
        ("stop", "stop"),
        ("Stop!", "stop"),
        ("STOP", "stop"),
        ("stop stop stop", "stop"),  # a repeat still counts as one stop
        ("stop it", "stop it"),
        ("be quiet", "be quiet"),
        ("Be Quiet.", "be quiet"),
        ("quiet", "quiet"),
        ("shut up", "shut up"),
        ("enough", "enough"),
        ("cancel", "cancel"),
        ("never mind", "never mind"),
        ("Never Mind!", "never mind"),
        ("hush", "hush"),
        ("Reachy, stop.", "stop"),  # a leading wake word is stripped
        ("hey reachy be quiet", "be quiet"),
        ("reachy never mind", "never mind"),
    ],
)
def test_a_whole_closed_phrase_is_a_stop(text, phrase):
    assert classify_stop(text) == StopResult(kind="stop", phrase=phrase)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "stopping by the shop",
        "don't stop the music",
        "the bus stop is on main street",
        "forget it",
        "please stop talking right now",
        "okay stop that now thanks",
        "go on",
        "why are you so quiet",
    ],
)
def test_other_speech_is_not_a_stop(text):
    assert classify_stop(text) == StopResult(kind="none", phrase=None)


def test_the_closed_list_holds_every_specified_phrase():
    assert STOP_PHRASES == (
        "stop",
        "stop it",
        "be quiet",
        "quiet",
        "shut up",
        "enough",
        "cancel",
        "never mind",
        "hush",
    )


def test_at_most_four_words_total_counts_after_wake_word_removal():
    assert classify_stop("reachy stop it") == StopResult(kind="stop", phrase="stop it")
    assert classify_stop("hey reachy shut up") == StopResult(kind="stop", phrase="shut up")


def test_the_unmute_phrase_is_one_exact_line():
    assert UNMUTE_PHRASE == "listen again"
    assert is_unmute("listen again") is True
    assert is_unmute("Listen Again!") is True
    assert is_unmute("hey reachy listen again") is True
    assert is_unmute("listen") is False
    assert is_unmute("listen again please") is False
    assert is_unmute("") is False


def test_plan_td4_phrases_are_the_commons_tuple():
    """The body's copy is the shared speech package's list, phrase for phrase and in order."""
    from maipai_bot_host.speech import kws

    assert STOP_PHRASES is kws.STOP_WORD_PHRASES
    assert UNMUTE_PHRASE is kws.UNMUTE_PHRASE


def test_a_stop_result_carries_no_clock_or_io():
    result = classify_stop("hush")
    assert isinstance(result, StopResult)
    assert result.kind in {"stop", "none"}
