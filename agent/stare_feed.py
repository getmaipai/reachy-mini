"""Look to wake on the Reachy Mini: camera pictures go to a worker in its own Python, the shared gate decides.

Off until Home turns on robot.wake.stare. The worker runs mediapipe inside ~/maipai-agent/stare/.venv, so nothing here
imports it at module level and a broken worker never takes the body down with it. Standard library only at import time.
"""
import json
import os
import struct
import subprocess
import sys
import threading
import time

from maipai_bot_host.presence import stare_wake
from maipai_bot_host.presence.stare_wake import Look, StareWake

EVERY_S = 0.2          # one picture every 0.2 s while the setting is on
# Once a face has turned to the robot the hold is timed with pictures this far apart. At 0.2 s a 0.5 s hold took 0.6 s:
# the picture at 0.4 s was too early and the next came at 0.6 s (2026-12-22). A read costs 20 ms with the robot at rest.
LOOK_EVERY_S = 0.1
LOOK_FAST_S = 1.5      # a look older than this has woke the robot or will not: back to the slow pace
RETRY_S = 600.0        # after a failure, wait ten minutes before trying again
ASK_TIMEOUT_S = 60.0           # the first answer waits for the model to load on the robot
REPORT_S = 2.0         # while a face is in view, say what the detector reads this often
# The robot sits on a table below the face. Someone looking at it keeps the head nearly level and lowers the eyes, so
# the camera sees the face from below: -27 to +9 degrees on a real face looking at the robot (2026-12-21), where the
# shared gate allows 20 either way around 0. The reading is moved by this much before the gate judges it.
LOW_VIEW_DEG = 10.0
SAME_FACE = 0.15       # of the picture width: a face this close to where one was is the same person
FORGET_S = 2.0         # a person not seen this long is forgotten
# The eye reading does not decide. On the robot (2026-12-21, a dim room, the face seen from below) one face turned to the
# robot read blink 0.00 then 0.98, and "looking up" 0.99 then "looking out" 1.00, within seconds: noise, and it turned
# every look away. Head direction, size and the hold decide; the eye reading is logged so this can be measured again.
EYES_DECIDE = False
# Owner, 2026-12-21, after the first real looks: "we need immediate: someone is staring, so I'm listening". The shared
# gate's holds (1.5, 1.0, 0.7 s) felt slow, so this robot holds for less.
HOLD_S = {"low": 1.0, "medium": 0.5, "high": 0.3}
# A person at a desk turns the head part of the way and the eyes the rest. The owner looking at the robot read head yaw
# -16 to -34 with the eyes turned back (0.7 to 0.97) and was turned away by the gate's 15 degrees. Up to this much head
# turn counts when the eyes come back toward the camera; a turned head with eyes straight ahead still does not.
SIDE_YAW_DEG = 45.0
EYES_BACK = 0.5
CHECK_S = 1.0          # with a face being read, ask whether one is still in view only this often (the question costs a call)


def gate_yaw(face):
    """The head turn the shared gate should judge: within its limit when the eyes make up for a part turned head."""
    yaw = face["yaw"]
    limit = stare_wake.MAX_YAW_DEG
    back = -face.get("eye_turn", 0.0) * (1 if yaw > 0 else -1)      # positive: the eyes are turned against the head turn
    if limit < abs(yaw) <= SIDE_YAW_DEG and back >= EYES_BACK:
        return limit if yaw > 0 else -limit
    return yaw
TALLY_S = 10.0         # and this often, how many pictures there were and what was in them


RAW = b"RAW0"          # a picture sent as plain pixels: this mark, width and height, then blue-green-red bytes
SEND_WIDTH = 640       # the detector reads at this width, so nothing wider crosses the pipe


def raw_picture(frame):
    """A camera frame (height x width x 3 array, BGR) as the bytes the worker reads, shrunk by whole steps. None for no frame.

    Measured on the robot 2026-12-21: asking the camera for a JPEG took 350 to 500 ms a picture in the busy body process,
    and the worker then decoded it again. Plain pixels at the reading size take a few ms.
    """
    if frame is None:
        return None
    step = max(1, -(-frame.shape[1] // SEND_WIDTH))
    small = frame[::step, ::step, :3]
    return RAW + struct.pack(">HH", small.shape[1], small.shape[0]) + small.tobytes()


def say(text):
    print(f"{time.strftime('%H:%M:%S')} look: {text}", file=sys.stderr, flush=True)


def verdict(look):
    """Why this face does or does not count as looking at the robot, in the gate's own limits."""
    if look is None:
        return "no face found"
    if not look.eyes_open:
        return "eyes shut or looking away"
    if look.size < stare_wake.MIN_SIZE:
        return f"too small or too far (needs {stare_wake.MIN_SIZE:g} of the picture)"
    if abs(look.yaw_deg) > stare_wake.MAX_YAW_DEG:
        return f"turned to the side (limit {stare_wake.MAX_YAW_DEG:g} deg)"
    if abs(look.pitch_deg) > stare_wake.MAX_PITCH_DEG:
        return f"tilted up or down (limit {stare_wake.MAX_PITCH_DEG:g} deg)"
    return "looking at me"


class Worker:
    """One long-lived process: send a length and a JPEG, get one JSON line back."""

    def __init__(self, argv):
        self.proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def ask(self, jpeg):
        """One dict per face in this picture, the largest first. OSError when the worker died."""
        hung = threading.Timer(ASK_TIMEOUT_S, self.proc.kill)   # ending the worker unblocks both the write and the read
        hung.daemon = True
        hung.start()
        try:
            self.proc.stdin.write(struct.pack(">I", len(jpeg)) + jpeg)
            self.proc.stdin.flush()
            line = self.proc.stdout.readline()
        finally:
            hung.cancel()
        if not line:
            raise OSError("the look to wake worker stopped answering")
        return json.loads(line)["faces"]

    def close(self):
        if self.proc.poll() is None:
            self.proc.kill()
        try:
            self.proc.wait(5)
        except subprocess.TimeoutExpired:
            pass
        for pipe in (self.proc.stdin, self.proc.stdout):
            try:
                pipe.close()
            except OSError:
                pass                    # the worker is gone and took the other end with it


def default_worker():
    """A worker in the stare venv, or FileNotFoundError saying what is missing. The packages are installed at
    setup time; this never starts the setup itself."""
    home = os.path.expanduser("~")
    python = os.path.join(home, "maipai-agent", "stare", ".venv", "bin", "python")
    model = os.path.join(home, "maipai-agent", "stare", "face_landmarker.task")
    here = os.path.dirname(os.path.abspath(__file__))
    worker_py = os.path.join(here, "stare_worker.py")
    for needed in (python, model):
        if not os.path.exists(needed):
            raise FileNotFoundError(f"{needed} is missing; run bash ~/maipai-agent/stare-setup.sh, then turn it on again")
    return Worker([python, "-u", worker_py, model])


class StareFeed:
    """Camera frames in, one wake out. Everything is injected, so tests need no camera and no mediapipe."""

    def __init__(self, grab, start_worker, on_stare, eligible, clock=time.monotonic, on_presence=None):
        self.grab, self.start_worker, self.on_stare = grab, start_worker, on_stare
        self.on_presence = on_presence      # called with (face in this picture?) once per picture read: the rest notice's only input
        self.eligible, self.clock = eligible, clock
        self.worker = None
        self.level = None
        self.blocked_until = 0.0
        self.stage = None            # the last stage said, so each change is logged once
        self.reported_at = -1e9
        self.was_eligible, self.check_at = False, -1e9
        self.retry_soon = False
        self.people = []             # one entry per face being followed: each person's look is judged alone
        self.fired_at = -1e9
        self.tally = {"pictures": 0, "none": 0, "face": 0, "looking": 0, "take_ms": 0.0, "read_ms": 0.0}
        self.tallied_at = None

    def _count(self, now, key, amount=1):
        self.tally[key] += amount
        if key.endswith("_ms"):
            return
        if self.tallied_at is None:
            self.tallied_at = now
        if now - self.tallied_at >= TALLY_S:
            t = self.tally
            say(f"last {TALLY_S:g} s: {t['pictures']} pictures read, {t['none']} times the camera gave none, "
                f"a face in {t['face']}, looking at me in {t['looking']}; a picture took "
                f"{t['take_ms'] / max(1, t['pictures'] + t['none']):.0f} ms to take and {t['read_ms'] / max(1, t['pictures']):.0f} ms to read")
            self.tally, self.tallied_at = dict.fromkeys(t, 0), now

    def _stage(self, stage, text=None):
        if stage != self.stage:
            self.stage = stage
            say(text or stage)

    def _close(self):
        if self.worker is not None:
            self.worker.close()
            self.worker = None

    def _fail(self, exc, now):
        self._close()
        self.stage = "failed"
        self.blocked_until = now + RETRY_S
        print(f"look to wake is not working ({type(exc).__name__}); run bash ~/maipai-agent/stare-setup.sh, "
              f"then turn it on again", file=sys.stderr, flush=True)

    def _person(self, x, now, taken):
        """The followed person nearest to x, or a new one. Two people never share a look."""
        near = [p for p in self.people if id(p) not in taken and abs(p["x"] - x) <= SAME_FACE]
        if near:
            return min(near, key=lambda p: abs(p["x"] - x))
        person = {"x": x, "gate": StareWake(self.level), "since": None, "seen": now, "stage": None, "said": -1e9}
        person["gate"].hold_s = HOLD_S.get(self.level, HOLD_S["medium"])
        self.people.append(person)
        return person

    def _away(self, now, keep=()):
        """Everyone not in this picture looked away; the gate forgives a short gap."""
        for person in self.people:
            if id(person) not in keep:
                person["gate"].update(now, None)
                if now - person["seen"] > stare_wake.GRACE_S:
                    person["since"] = None
        self.people = [p for p in self.people if now - p["seen"] <= FORGET_S]

    def every(self, now):
        """How far apart the pictures are now: close together while someone has just turned to the robot, so the hold is timed well."""
        import thermal_shed
        interval = 1.0 / thermal_shed.SHED.vision_hz
        if any(p["since"] is not None and now - p["since"] <= LOOK_FAST_S for p in self.people):
            return LOOK_EVERY_S if thermal_shed.SHED.vision_hz >= 5.0 else max(LOOK_EVERY_S, interval)
        return max(EVERY_S, interval)

    def step(self, on, sensitivity="medium"):
        """One tick: at most one picture out and its answer in."""
        now = self.clock()
        if not on:
            if self.level is not None:
                self._stage("off", "off (the setting, or the camera is off)")
            self._close()
            self.level, self.people = None, []
            return
        if self.level != sensitivity:
            self.level, self.people, self.stage = sensitivity, [], None
            self._stage("on", f"watching, sensitivity {sensitivity}, a look must be held "
                              f"{HOLD_S.get(sensitivity, HOLD_S['medium']):g} s")
        # Asked every tick while paused (a look must start at once), and only now and then while faces are being read.
        if now >= self.check_at or not self.was_eligible:
            self.was_eligible = bool(self.eligible())
            self.check_at = now + CHECK_S
        if not self.was_eligible:
            self._away(now)
            self._stage("paused", "paused (no face in view, or the head is searching)")
            return
        if now < self.blocked_until:
            return
        if self.worker is None:
            try:
                self.worker = self.start_worker()
            except (OSError, ValueError) as exc:
                self._fail(exc, now)
                return
        began = time.monotonic()
        jpeg = self.grab()
        self._count(now, "take_ms", (time.monotonic() - began) * 1000)
        if not jpeg:
            self._count(now, "none")
            self.retry_soon = True       # no new picture yet: look again in a moment, not a whole EVERY_S later
            return
        began = time.monotonic()
        try:
            faces = self.worker.ask(jpeg)
        except (OSError, ValueError) as exc:
            self._fail(exc, now)
            return
        self._count(now, "read_ms", (time.monotonic() - began) * 1000)
        faces = [faces] if isinstance(faces, dict) else list(faces or [])
        self._count(now, "pictures")
        if self.on_presence is not None:
            self.on_presence(bool(faces))
        if not faces and self.stage not in ("on", "paused", "no face"):
            say("the detector finds no face now")
        self.stage = "faces" if faces else "no face"
        taken, woke = set(), None
        for face in faces:
            x = float(face.get("x", 0.5))
            person = self._person(x, now, taken)
            taken.add(id(person))
            look = Look(gate_yaw(face), face["pitch"] + LOW_VIEW_DEG, face["size"], face["eyes"] if EYES_DECIDE else True)
            why = verdict(look)
            facing = why == "looking at me"
            person["since"] = (now if person["since"] is None else person["since"]) if facing else None
            person["x"], person["seen"] = x, now
            held = 0.0 if person["since"] is None else now - person["since"]
            self._count(now, "looking" if facing else "face")
            if person["stage"] != why or now - person["said"] >= REPORT_S:
                person["stage"], person["said"] = why, now
                say(f"face at {x:.2f} of {len(faces)}: yaw {face['yaw']:.0f} (eyes turned back {face.get('eye_turn', 0.0):+.2f}) pitch {face['pitch']:.0f} (judged as "
                    f"{look.pitch_deg:.0f}) size {look.size:.2f} eyes read {'on me' if face['eyes'] else 'away'} "
                    f"({face.get('read', 'not read')}{'' if EYES_DECIDE else ', not deciding'}): {why}{f', held {held:.1f} s' if facing else ''}")
            if person["gate"].update(now, look) and woke is None:
                woke = (x, held)
        self._away(now, taken)
        if woke is not None:
            if now - self.fired_at < stare_wake.COOLDOWN_S:
                say(f"the face at {woke[0]:.2f} held a look {woke[1]:.1f} s: not waking, one woke it a moment ago")
                return
            self.fired_at = now
            say(f"the face at {woke[0]:.2f} held a look {woke[1]:.1f} s: waking")
            self.on_stare()

    def run(self, enabled, sensitivity, stopping):
        """Run until stopping. sensitivity is a callable returning low, medium or high."""
        try:
            wait = EVERY_S
            while not stopping.wait(wait):
                began = time.monotonic()
                try:
                    self.step(enabled.is_set(), sensitivity())
                except Exception as exc:          # one bad frame or read must not end look to wake until a restart
                    self._close()
                    self.people, self.stage = [], "failed"
                    print(f"look to wake hit an error ({type(exc).__name__}: {exc}); it tries again in {RETRY_S:g} s. "
                          f"If this keeps happening, restart the robot.", file=sys.stderr, flush=True)
                    wait = RETRY_S
                    continue
                # The reading takes 0.1 to 0.25 s on the robot; waiting EVERY_S on top gave two pictures a second, and one
                # missed picture then ended a look. The wait is what is left of EVERY_S.
                wait = 0.03 if self.retry_soon else max(0.02, self.every(self.clock()) - (time.monotonic() - began))
                self.retry_soon = False
        finally:
            self._close()
