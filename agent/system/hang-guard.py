"""Run the agent service and end it when it hangs or grows too large, so the every-5-minutes job starts a fresh one.

Usage (run.sh): python hang-guard.py /path/to/agent_service.py
A healthy service sleeps on its main thread many times a second; each sleep re-arms a C-level timer (faulthandler), which still fires when
Python itself is stuck. AGENT_HANG_S is the silence that counts as hung (default 180, 0 turns it off). AGENT_MEM_MAX_MB caps the service
process's resident memory (default 1024, 0 turns it off); child processes are not counted.
Placement: Reachy-only body tooling. Upstream: none.
"""
import faulthandler
import importlib.util
import os
import resource
import sys
import threading
import time


def number(name, default):
    try:
        return float(os.environ.get(name, "").strip('"') or default)
    except ValueError:
        return default


def resident_mb():
    try:
        with open("/proc/self/statm") as f:
            return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 1048576
    except OSError:   # not Linux (offline tests): the peak, in bytes on a Mac
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1048576


def guard(hang_s, mem_mb):
    real_sleep = time.sleep
    main = threading.main_thread()
    every = min(5.0, hang_s / 4) if hang_s > 0 else 5.0
    due = [0.0]

    def beat():
        now = time.monotonic()
        if now < due[0]:
            return
        due[0] = now + every
        if hang_s > 0:
            faulthandler.dump_traceback_later(hang_s, exit=True)
        if mem_mb > 0 and resident_mb() > mem_mb:
            print(f"hang guard: the agent uses {resident_mb():.0f} MB, over AGENT_MEM_MAX_MB={mem_mb:.0f}; ending it so it starts fresh",
                  file=sys.stderr, flush=True)
            os._exit(1)

    def sleep(seconds):
        if threading.current_thread() is main:
            beat()
        real_sleep(seconds)

    time.sleep = sleep
    beat()


def main():
    path = os.path.abspath(sys.argv[1])
    # The kit lock is held by the flock parent; keep it out of child processes, so one left behind cannot block the restart.
    for fd in range(3, 64):
        try:
            os.set_inheritable(fd, False)
        except OSError:
            pass
    guard(number("AGENT_HANG_S", 180), number("AGENT_MEM_MAX_MB", 1024))
    sys.path[0] = os.path.dirname(path)
    # Not runpy: sys.argv must stay as it is, so the service's own restart (execv of sys.argv) comes back through this guard.
    spec = importlib.util.spec_from_file_location("__main__", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["__main__"] = module
    spec.loader.exec_module(module)


if __name__ == "__main__":
    main()
