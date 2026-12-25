# Placement: host (Reachy's part of the shared Time page: the robot sets its own clock)
"""What only this robot's host adds to the shared Time page (commons ``maipai_bot_host.time_page``).

Reachy's clock is the Raspberry Pi's own (it keeps time itself and can jump at boot, see docs/dev/agent/design-lessons.md); this host does not change it. So the page
shows one plain line and leaves the source and zone controls off (``supported`` is false); the Test button still works, because it measures this computer, not the robot."""

from __future__ import annotations

from typing import Any

LINE = "The robot keeps its own time and sets it by itself. You can still test a time server from this computer below."


def read(unit: str) -> dict[str, Any]:
    return {"supported": False, "source": "host", "state": "unsupported", "line": LINE, "zone": None}
