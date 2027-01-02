"""The robot dashboard's copy of the room numbers: one file in the robot's memory (/dev/shm), never on its disk.

It holds the current block, its time and what Home last said about hearing help, and nothing else: no history, audio, words or
names, and it is never logged. It is replaced whole, removed when the hub stops asking, when the service stops and when the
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
KEYS = ("talk_share", "talk_through_wake", "directions_deg", "background_dbfs")

_lock = threading.RLock()             # the stop handler may interrupt a write on the same thread
_block = _at = _hearing = None


def block(numbers):
    """The newest room block."""
    global _block, _at
    with _lock:
        _block, _at = {key: numbers.get(key) for key in KEYS}, time.time()
        _write()


def hearing(on, reason):
    """What Home last said about hearing help."""
    global _hearing
    with _lock:
        _hearing = [bool(on), str(reason)]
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
            json.dump({"block": _block, "t": _at, "hearing": _hearing}, out, separators=(",", ":"))
        os.replace(temp, os.path.join(ROOM_DIR, NAME))
    except OSError:                   # no /dev/shm: the dashboard shows nothing known
        if temp:
            try:
                os.remove(temp)
            except OSError:
                pass


def start():
    """Called once as the service starts: clear what a crash left, and clear again when the service stops."""
    remove()
    atexit.register(remove)
    if threading.current_thread() is not threading.main_thread():
        return

    def stop(number, frame):
        remove()
        signal.signal(number, signal.SIG_DFL)
        os.kill(os.getpid(), number)

    signal.signal(signal.SIGTERM, stop)
