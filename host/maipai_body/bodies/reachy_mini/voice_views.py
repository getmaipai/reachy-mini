"""Voice list adapter for the dashboard settings page.

Stock robots carry nine fixed voices that belong to the personality, with no
downloads. Mini robots carry their own downloadable voice list. This module
turns either source into one JSON-serializable shape the shared picker can
render.
"""

from __future__ import annotations

STOCK_VOICES = [
    "Aiden",
    "Ryan",
    "Dylan",
    "Eric",
    "Ono_Anna",
    "Serena",
    "Sohee",
    "Uncle_Fu",
    "Vivian",
]

DEFAULT_VOICE = "Aiden"


def _entries(names: list[str], selected: str) -> list[dict]:
    return [{"name": name, "current": name == selected} for name in names]


def view(mode: str, current: str | None, mini_voices: list[str] | None) -> dict:
    """Build a voice list view for the dashboard.

    mode 'stock' lists the nine fixed Stock voices, read-only, no downloads.
    mode 'mini' lists mini_voices with the current one marked.
    Any other mode gives an empty list and a plain sentence saying why and
    what to do next. An unknown current voice falls back to the default and
    the note says so.
    """
    if mode == "stock":
        selected = current if current in STOCK_VOICES else DEFAULT_VOICE
        fell_back = current is not None and current != selected
        note = (
            "The stock robot has nine fixed voices that belong to the "
            "personality, so there is nothing to download."
        )
        if fell_back:
            note += (
                f" Voice '{current}' was not found, so the default voice "
                f"'{selected}' is active instead."
            )
        return {
            "mode": mode,
            "voices": _entries(STOCK_VOICES, selected),
            "selected": selected,
            "read_only": True,
            "downloads": False,
            "fell_back": fell_back,
            "note": note,
        }

    if mode == "mini":
        names = list(mini_voices or [])
        if not names:
            return {
                "mode": mode,
                "voices": [],
                "selected": None,
                "read_only": False,
                "downloads": True,
                "fell_back": False,
                "note": (
                    "No local voices are installed yet. Download a voice "
                    "below to give the Mini a voice of its own."
                ),
            }
        selected = current if current in names else names[0]
        fell_back = current is not None and current != selected
        note = "Local voices live on the Mini and can be downloaded here."
        if fell_back:
            note += (
                f" Voice '{current}' was not found, so '{selected}' is "
                f"active instead."
            )
        return {
            "mode": mode,
            "voices": _entries(names, selected),
            "selected": selected,
            "read_only": False,
            "downloads": True,
            "fell_back": fell_back,
            "note": note,
        }

    return {
        "mode": mode,
        "voices": [],
        "selected": None,
        "read_only": False,
        "downloads": False,
        "fell_back": False,
        "note": (
            "The voice list is unavailable because this robot reports no "
            "voice source. Open Settings and pick a robot profile to see "
            "the available voices."
        ),
    }