"""People and sources (HP1 of docs/design/reachy-experience/people-and-sources-design.md).

Imported only when the Home brain is active: `people_memory` is a MaiPai Home feature, so Mini, Own and Stock never load this package.
"""
from __future__ import annotations

PEOPLE_MEMORY = "people_memory"
HOME_BRAIN_KIND = "home"


def people_memory_provided(brain_kind: str | None) -> bool:
    """True only for the Home brain kind. The body declares the capability; the brain provides it (proposal P1)."""
    return brain_kind == HOME_BRAIN_KIND
