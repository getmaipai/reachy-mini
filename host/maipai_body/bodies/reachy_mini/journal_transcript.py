"""Parse the daemon journal transcript lines the stock conversation app writes.

The app logs each finished transcript as a fragment like `role=user content=hello there` or
`role=assistant content=Hi!`, optionally behind prefix noise: an ISO or syslog timestamp,
a hostname, a unit name and pid, and a logger banner. parse_line turns one line into a
TranscriptEvent (or None), and TailParser buffers partial lines across chunk boundaries so
a journal stream can be fed in whatever pieces arrive.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Longest text kept from one transcript line; longer texts are cut here.
MAX_TEXT = 2000

# The transcript fragment itself: role, then everything up to end of line is the content.
_FRAGMENT = re.compile(r"role=(user|assistant)\s+content=(.*)")

# A leading ISO timestamp (date and time, optional fraction and zone) or a syslog
# timestamp ("Dec 10 20:55:11"). Everything after it may still hold more prefix noise.
_TIMESTAMP = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?"
    r"|[A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})\s+"
)


@dataclass(frozen=True)
class TranscriptEvent:
    """One finished transcript from the daemon journal."""

    role: str  # "user" or "assistant"
    text: str
    timestamp: str | None  # raw journal timestamp when the line carried one, else None


def parse_line(line: str) -> TranscriptEvent | None:
    """Return the event for one journal line, or None when it holds no transcript.

    Handles a leading ISO or syslog timestamp, extra prefix noise (hostname, unit name,
    pid, logger banner), trailing whitespace, empty content and very long text.
    """
    rest = line.strip()
    if not rest:
        return None

    timestamp: str | None = None
    stamp = _TIMESTAMP.match(rest)
    if stamp:
        timestamp = stamp.group("ts")
        rest = rest[stamp.end():]

    match = _FRAGMENT.search(rest)
    if match is None:
        return None

    role, text = match.group(1), match.group(2).strip()
    if not text:
        return None
    return TranscriptEvent(role=role, text=text[:MAX_TEXT], timestamp=timestamp)


class TailParser:
    """Feed journal chunks in; get back the events for the lines that completed."""

    def __init__(self) -> None:
        self._buffer = ""

    def feed(self, chunk: str) -> list[TranscriptEvent]:
        """Add one chunk of journal output and return the events for complete lines."""
        self._buffer += chunk
        events: list[TranscriptEvent] = []
        while "\n" in self._buffer:
            line, self._buffer = self._buffer.split("\n", 1)
            event = parse_line(line)
            if event is not None:
                events.append(event)
        return events

    def flush(self) -> list[TranscriptEvent]:
        """Parse whatever partial line is left in the buffer, then empty it."""
        line, self._buffer = self._buffer, ""
        event = parse_line(line)
        return [event] if event is not None else []
