"""The robot dashboard's copy of the room card: one file in the robot's memory (/dev/shm), never on its disk.

It holds the current room block, its time and what Home last said about hearing help, and nothing else: no history, audio,
words or names, and it is never logged. The block goes in only while ``SHOW_ROOM_NUMBERS`` is on. It is replaced whole, removed when the hub stops asking, when the service stops and when the
service starts (a file left by a crash must not show). Standard library only.
"""
import atexit
import json
import os
import signal
import tempfile
import threading
import time

ROOM_DIR = "/dev/shm/maipai-mind"     # memory only; not taken from the environment, so it can never point at the disk
NAME = "room.json"
# Home rule A1 (no sensor reading or score readable by anyone) was amended by the owner for this: the four room numbers may be
# shown live on the robot's own dashboard, from memory only, never stored. Off, the file holds only hearing help and the card
# shows no numbers. The hub that asked gets the numbers either way.
SHOW_ROOM_NUMBERS = True
KEYS = ("talk_share", "talk_through_wake", "directions_deg", "background_dbfs")
OFF_REASONS = ("ambient", "not_robot")     # listening all the time is off at the hub: it asks for no numbers any more

_lock = threading.RLock()             # the stop handler may interrupt a write on the same thread
_block = _at = _hearing = None
_allowed = False                      # a hub asks; read and changed only under the lock, so a late writer cannot bring the file back


def allow(asked):
    """Whether values may be written at all. When not, what was held goes."""
    global _allowed
    with _lock:
        if not asked or not _allowed:
            remove()                  # a new ask starts with nothing from before
        _allowed = bool(asked)


def last_word(on, reason):
    """What Home said as it stopped asking: kept alone, so the card can say why. Nothing else is taken until a hub asks."""
    global _allowed, _at, _hearing
    with _lock:
        remove()
        _allowed = False
        _at, _hearing = time.time(), [bool(on), str(reason)]
        _write()


def block(numbers):
    """A new room block. Kept only with ``SHOW_ROOM_NUMBERS``; without it, it just says the held value is still current."""
    global _block, _at
    with _lock:
        if not _allowed:
            return
        if SHOW_ROOM_NUMBERS:
            _block = {key: numbers.get(key) for key in KEYS}
        elif _hearing is None:
            return
        _at = time.time()
        _write()


def hearing(on, reason):
    """What Home last said about hearing help."""
    global _at, _hearing
    with _lock:
        if _allowed:
            _hearing = [bool(on), str(reason)]
            if not SHOW_ROOM_NUMBERS:
                _at = time.time()
            _write()


def remove():
    """Forget the values and take the file away."""
    global _block, _at, _hearing
    with _lock:
        _block = _at = _hearing = None
        try:
            os.remove(os.path.join(ROOM_DIR, NAME))
        except OSError:
            pass


def _write():
    temp = None
    try:
        os.makedirs(ROOM_DIR, mode=0o700, exist_ok=True)
        handle, temp = tempfile.mkstemp(prefix="room-", dir=ROOM_DIR)     # mkstemp makes it 0600
        with os.fdopen(handle, "w") as out:
            held = {"t": _at, "hearing": _hearing}
            if SHOW_ROOM_NUMBERS:
                held["block"] = _block
            json.dump(held, out, separators=(",", ":"))
        os.replace(temp, os.path.join(ROOM_DIR, NAME))
    except OSError:                   # no /dev/shm: the dashboard shows nothing known
        if temp:
            try:
                os.remove(temp)
            except OSError:
                pass


def start():
    """Called once as the service starts: clear what a crash left, and clear again when the service stops."""
    allow(False)
    atexit.register(lambda: allow(False))
    if threading.current_thread() is not threading.main_thread():
        return

    def stop(number, frame):
        allow(False)
        signal.signal(number, signal.SIG_DFL)
        os.kill(os.getpid(), number)

    signal.signal(signal.SIGTERM, stop)
