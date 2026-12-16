"""Caption rows: a reply cut into short lines, and the reply type that says how many characters a row holds and whether it is spoken.

Shared by the interpreter and the language coach; imports nothing from any bot."""

from __future__ import annotations

import textwrap

ROW_CHARS = 36  # one caption row


class Styled(str):
    """A reply with its display style: ``row_chars`` characters to a row, and ``speak`` (spoken as well as captioned, or captions only)."""

    row_chars: int
    speak: bool

    def __new__(cls, text: str, *, row_chars: int = ROW_CHARS, speak: bool = True) -> Styled:
        value = super().__new__(cls, text)
        value.row_chars = row_chars
        value.speak = speak
        return value


def pieces(text: str, limit: int = ROW_CHARS) -> list[str]:
    """The text cut at spaces into rows of at most ``limit`` characters (a word longer than a row is split)."""
    return textwrap.wrap(" ".join(text.split()), width=max(1, limit), break_long_words=True, break_on_hyphens=False)
