"""Lowercase the text, drop punctuation, strip a leading wake word ("reachy" or "hey reachy"), then accept when four words or fewer remain and those words are exactly one closed stop phrase, so repeats like "stop stop stop" pass while longer sentences that only contain a stop word do not.

The same normalization feeds is_unmute for the single phrase heard while muted.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

STOP_PHRASES: tuple[str, ...] = (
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

UNMUTE_PHRASE = "listen again"

MAX_WORDS = 4

_WAKES: tuple[tuple[str, ...], ...] = (("hey", "reachy"), ("reachy",))

# Letters, digits and apostrophes survive; everything else becomes a space.
_KEEP = re.compile(r"[^0-9a-z']+")


@dataclass(frozen=True)
class StopResult:
    """What a transcript line matched: kind is "stop" or "none"."""

    kind: str
    phrase: str | None = None


def _words(text: str) -> list[str]:
    lowered = text.lower()
    return [w for w in _KEEP.sub(" ", lowered).split() if w]


def _strip_wake(words: list[str]) -> list[str]:
    for wake in _WAKES:
        n = len(wake)
        if len(words) >= n and words[:n] == list(wake):
            return words[n:]
    return words


def classify_stop(text: str) -> StopResult:
    """Return a stop result for one transcript line."""
    words = _strip_wake(_words(text))
    if not words or len(words) > MAX_WORDS:
        return StopResult(kind="none")
    # Longest phrase first so "stop it" wins over "stop".
    for phrase in sorted(STOP_PHRASES, key=len, reverse=True):
        expected = phrase.split()
        if len(words) == len(expected) and words == expected:
            return StopResult(kind="stop", phrase=phrase)
        # A repeated command still counts as one stop.
        if len(words) % len(expected) == 0 and all(
            words[i : i + len(expected)] == expected
            for i in range(0, len(words), len(expected))
        ):
            return StopResult(kind="stop", phrase=phrase)
    return StopResult(kind="none")


def is_unmute(text: str) -> bool:
    """True when the line is the unmute phrase, with or without a wake word."""
    words = _strip_wake(_words(text))
    return words == UNMUTE_PHRASE.split()
