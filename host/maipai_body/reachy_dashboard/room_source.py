"""Feed the shared room card from the robot's memory, over the dashboard's ssh link, only when the card asks.

The MaiPai Agent keeps one current value in ``/dev/shm`` (agent/room_file.py). This reads it and hands it to the shared view;
the shared route then answers. Nothing is kept here but the time of the last block taken.
"""
from __future__ import annotations

import threading
import time

from maipai_bot_host.presence import room_talk_view

TTL = 4.0  # seconds one answer is reused; the card asks every 5 s

_lock = threading.Lock()
_asked_at = float("-inf")
_taken: float | None = None


def reset() -> None:
    """Nothing is known."""
    global _asked_at, _taken
    with _lock:
        _asked_at, _taken = float("-inf"), None
        room_talk_view.reset()


def refresh(kit) -> None:
    """Take what the robot holds now. A block is taken once, so a robot that stopped goes stale in the view."""
    global _asked_at, _taken
    with _lock:
        if time.monotonic() - _asked_at < TTL:
            return
        _asked_at = time.monotonic()
        got = kit.room()
        if got is None:
            _taken = None
            room_talk_view.reset()
            return
        now, held = got
        block, at, hearing = held.get("block"), held.get("t"), held.get("hearing")
        if isinstance(block, dict) and isinstance(at, int | float) and at != _taken and now - at <= room_talk_view.STALE_AFTER_S:
            _taken = at
            room_talk_view.update(block)
        if isinstance(hearing, list) and len(hearing) == 2:
            room_talk_view.hub_said(hearing[0] is True, str(hearing[1]))
