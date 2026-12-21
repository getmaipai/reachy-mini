"""Look to wake on the Reachy Mini: camera pictures go to a worker in its own Python, the shared gate decides.

Off until Home turns on robot.wake.stare. The worker runs mediapipe inside ~/maipai-agent/stare/.venv, so nothing here
imports it at module level and a broken worker never takes the body down with it. Standard library only at import time.
"""
import json
import os
import struct
import subprocess
import sys
import time

from maipai_bot_host.presence.stare_wake import Look, StareWake

EVERY_S = 0.2          # one picture every 0.2 s while the setting is on
RETRY_S = 600.0        # after a failure, wait ten minutes before trying again


class Worker:
    """One long-lived process: send a length and a JPEG, get one JSON line back."""

    def __init__(self, argv):
        self.proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def ask(self, jpeg):
        """The face dict for this picture, or None when no face was found. OSError when the worker died."""
        self.proc.stdin.write(struct.pack(">I", len(jpeg)) + jpeg)
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise OSError("the look to wake worker stopped answering")
        return json.loads(line)["face"]

    def close(self):
        if self.proc.poll() is None:
            self.proc.kill()
        try:
            self.proc.wait(5)
        except subprocess.TimeoutExpired:
            pass


setup_started = False


def _install_once(here):
    """The detector is missing: install it in the background, once per run of the agent."""
    global setup_started
    if setup_started:
        return
    setup_started = True
    try:
        subprocess.Popen(["bash", os.path.join(here, "stare-setup.sh")], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as exc:
        print(f"could not install look to wake ({type(exc).__name__}); run bash ~/maipai-agent/stare-setup.sh",
              file=sys.stderr, flush=True)


def default_worker():
    """A worker in the stare venv, or FileNotFoundError saying what is missing."""
    home = os.path.expanduser("~")
    python = os.path.join(home, "maipai-agent", "stare", ".venv", "bin", "python")
    model = os.path.join(home, "maipai-agent", "stare", "face_landmarker.task")
    here = os.path.dirname(os.path.abspath(__file__))
    worker_py = os.path.join(here, "stare_worker.py")
    for needed in (python, model):
        if not os.path.exists(needed):
            _install_once(here)
            raise FileNotFoundError(f"{needed} is missing; installing it, or run bash ~/maipai-agent/stare-setup.sh")
    return Worker([python, "-u", worker_py, model])


class StareFeed:
    """Camera frames in, one wake out. Everything is injected, so tests need no camera and no mediapipe."""

    def __init__(self, grab, start_worker, on_stare, eligible, clock=time.monotonic):
        self.grab, self.start_worker, self.on_stare = grab, start_worker, on_stare
        self.eligible, self.clock = eligible, clock
        self.worker = None
        self.gate = None
        self.level = None
        self.blocked_until = 0.0

    def _close(self):
        if self.worker is not None:
            self.worker.close()
            self.worker = None

    def _fail(self, exc, now):
        self._close()
        self.blocked_until = now + RETRY_S
        print(f"look to wake is not working ({type(exc).__name__}); run bash ~/maipai-agent/stare-setup.sh, "
              f"then turn it on again", file=sys.stderr, flush=True)

    def step(self, on, sensitivity="medium"):
        """One tick: at most one picture out and its answer in."""
        now = self.clock()
        if not on:
            self._close()
            self.gate = None
            self.level = None
            return
        if self.gate is None or self.level != sensitivity:
            self.gate = StareWake(sensitivity)
            self.level = sensitivity
        if not self.eligible():
            self.gate.update(now, None)      # counts as looked away; the gate forgives a short gap
            return
        if now < self.blocked_until:
            return
        if self.worker is None:
            try:
                self.worker = self.start_worker()
            except (OSError, ValueError) as exc:
                self._fail(exc, now)
                return
        jpeg = self.grab()
        if not jpeg:
            return
        try:
            face = self.worker.ask(jpeg)
        except (OSError, ValueError) as exc:
            self._fail(exc, now)
            return
        look = None if face is None else Look(face["yaw"], face["pitch"], face["size"], face["eyes"])
        if self.gate.update(now, look):
            self.on_stare()

    def run(self, enabled, sensitivity, stopping):
        """Run until stopping. sensitivity is a callable returning low, medium or high."""
        try:
            while not stopping.wait(EVERY_S):
                self.step(enabled.is_set(), sensitivity())
        finally:
            self._close()
