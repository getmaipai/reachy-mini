"""Caption rows: a reply cut into short lines, and the reply type that says how many characters a row holds and whether it is spoken.

The definitions live in `maipai_packages.captions` (the packages that caption replies use them without importing this body);
this module keeps the body's own name for them, and they are the same objects."""

from __future__ import annotations

from maipai_packages.captions import ROW_CHARS, Styled, pieces

__all__ = ["ROW_CHARS", "Styled", "pieces"]
