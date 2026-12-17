"""A stand-in for the sound card player in the end-to-end client tests, and the wait that goes with it."""
import shlex
import time

FAIL_AFTER_S = 30.0     # how long a test waits for something before it fails; a passing test never spends it


def playback_command(path):
    """Write what is played to path from a background reader.

    The client gives its player 2 s after closing it, then kills it. On a loaded computer a player process may not have
    started by then, and the file stays empty. The shell here returns at once and leaves the reader running, so nothing
    is lost. File descriptor 3 carries the input across, because a background job's standard input is /dev/null."""
    return "sh -c " + shlex.quote(f"exec 3<&0; cat <&3 > {shlex.quote(str(path))} &")


def wait_until(check):
    """Wait for check() to be true; returns its last value."""
    deadline = time.monotonic() + FAIL_AFTER_S
    while not check() and time.monotonic() < deadline:
        time.sleep(0.01)
    return check()


def size_of(path):
    return path.stat().st_size if path.exists() else 0
