"""The Pollen panel on the dashboard: personalities, gestures, clips and language (slice 5).

Each section is one JSON-RPC call over ``app_endpoint._call`` (port 7860).
Only methods written down somewhere real are called: ``personalities.list`` in
docs/dev/stock-robot/personality-and-tools.md and ``language.get`` in the RPC list of
docs/dev/stock-robot/conversation.md. A section whose call fails or comes back garbled
reports ok=False with a plain message; a section with no known read method reports
ok=False too, so nothing is ever guessed. Nothing here writes.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

ROBOT_SILENT = "The robot did not answer. Check it is awake, then reload this page."

GESTURES_UNAVAILABLE = (
    "Gestures are unavailable because the stock app documents gesture writes only, "
    "so there is no known read method. Check the RPC list in "
    "docs/dev/stock-robot/conversation.md and add the read method to this panel."
)

CLIPS_UNAVAILABLE = (
    "Clips are unavailable because the stock app documents recorded moves "
    "without a JSON-RPC read method. Check the RPC list in "
    "docs/dev/stock-robot/conversation.md and add the read method to this panel."
)


def _section(reply: Any) -> dict:
    """A reply is usable only when it is a dict; anything else means the robot did not answer."""
    if not isinstance(reply, dict):
        return {"ok": False, "message": ROBOT_SILENT}
    return {"ok": True, **reply}


class PollenPanel:
    """Reads the four Pollen sections with an injected ``call(method, params)``."""

    def __init__(self, call: Callable[[str, dict], Any]) -> None:
        self._call = call

    def _read(self, method: str) -> dict:
        try:
            return _section(self._call(method, {}))
        except Exception:
            return {"ok": False, "message": ROBOT_SILENT}

    @staticmethod
    def _unavailable(message: str) -> dict:
        """A section with no known read method: say why it is empty and what to do next."""
        return {"ok": False, "message": message}

    def snapshot(self) -> dict:
        """One entry per section: personalities, gestures, clips and language, each ok or not."""
        personalities = self._read("personalities.list")
        if personalities["ok"]:
            entries = personalities.get("personalities")
            personalities["personalities"] = list(entries) if isinstance(entries, list) else []

        gestures = self._unavailable(GESTURES_UNAVAILABLE)

        clips = self._unavailable(CLIPS_UNAVAILABLE)

        language = self._read("language.get")
        if language["ok"]:
            language.setdefault("language", None)

        return {
            "personalities": personalities,
            "gestures": gestures,
            "clips": clips,
            "language": language,
        }
