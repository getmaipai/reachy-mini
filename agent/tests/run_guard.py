"""Stop a test run that runs away. A kit loop left running under fake clocks once grew to 180 GB (2026-12-21).

A side thread checks the process twice a minute or so and ends it, naming the test it was in, when it holds too much
memory or has run far longer than the suite takes.
"""
import os
import resource
import sys
import threading
import time

MAX_MB = 4096
MAX_SECONDS = 1800
EVERY_S = 2.0


def peak_mb():
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / (1024 * 1024) if sys.platform == "darwin" else peak / 1024


def too_much(mb, seconds):
    """Why the run must stop now, or None."""
    if mb > MAX_MB:
        return f"it used {mb:.0f} MB of memory (limit {MAX_MB})"
    if seconds > MAX_SECONDS:
        return f"it ran {seconds:.0f} s (limit {MAX_SECONDS})"
    return None


def start():
    began = time.monotonic()
    wait = threading.Event()        # not time.sleep: tests patch that

    def watch(clock=time.monotonic):
        while not wait.wait(EVERY_S):
            why = too_much(peak_mb(), clock() - began)
            if why:
                os.write(2, f"\nrun_guard: stopped the tests because {why}, in {os.environ.get('PYTEST_CURRENT_TEST', 'no test')}. "
                            "Find the loop or list that test leaves growing, then run again.\n".encode())
                os._exit(70)

    threading.Thread(target=watch, daemon=True, name="run-guard").start()
