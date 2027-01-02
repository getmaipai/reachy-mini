"""Feed the shared room card from the robot's memory, over the dashboard's ssh link, only when the card asks.

The MaiPai Agent keeps one current value in ``/dev/shm`` (agent/room_file.py). This reads it and hands it to the shared view;
the shared route then answers. Nothing is kept here but the time of the last block taken.
"""
from __future__ import annotations

import threading
import time

from maipai_bot_host.presence import room_talk_view

OFF_REASONS = ("ambient", "not_robot")  # agent/room_file.py: Home stopped asking; said once, so it does not age out
TTL = 4.0  # seconds one answer is reused; the card asks every 5 s

_lock = threading.Lock()
_asked_at = float("-inf")
_taken: float | None = None


def reset() -> None:
    """Nothing is known."""
    global _asked_at
    with _lock:
        _asked_at = float("-inf")
        _forget()


def _forget() -> None:
    global _taken
    _taken = None
    room_talk_view.reset()


def refresh(kit) -> None:
    """Take what the robot holds now. While another request is reading, this one returns and shows the last values."""
    global _asked_at
    if not _lock.acquire(blocking=False):
        return
    try:
        if time.monotonic() - _asked_at < TTL:
            return
        try:
            _take(kit.room())
        finally:
            _asked_at = time.monotonic()
    finally:
        _lock.release()


def _take(got) -> None:
    """The held value counts only while its own time on the robot's clock is inside the window; otherwise nothing is known.
    A block is there only when the robot's agent/room_file.py has ``SHOW_ROOM_NUMBERS`` on."""
    global _taken
    now, held = got if got is not None else (0.0, {})
    block, at, hearing = held.get("block"), held.get("t"), held.get("hearing")
    if block is None and isinstance(hearing, list) and len(hearing) == 2 and hearing[0] is False and hearing[1] in OFF_REASONS:
        _forget()
        room_talk_view.hub_said(False, hearing[1])
        return
    if not isinstance(at, int | float) or now - at > room_talk_view.STALE_AFTER_S:
        _forget()
        return
    if isinstance(block, dict) and at != _taken:
        _taken = at
        room_talk_view.update(block)
    if isinstance(hearing, list) and len(hearing) == 2:
        room_talk_view.hub_said(hearing[0] is True, str(hearing[1]))
