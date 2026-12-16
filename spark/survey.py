"""The room survey: a sweep of head angles that sends one picture per view to MaiPai Home's place memory.

Standard library only, so both the kit service and the robot-side helper can import it.
"""
import base64
import os
import sys
import time


def sweep_yaws(limit_deg=150.0, step_deg=45.0):
    """Return yaw targets from negative to positive through zero, never beyond the limit."""
    if step_deg <= 0:
        raise ValueError("The step size must be greater than zero. Pick a step like 45.0.")
    steps = int(limit_deg // step_deg)
    return [round(i * step_deg, 6) for i in range(-steps, steps + 1)]


def _turned(move, yaw, pitch, sleep):
    """Make one move, trying a second time: the daemon now and then fails a goto that works when asked again."""
    for attempt in (1, 2):
        try:
            move(yaw, pitch)
            return True
        except Exception as exc:
            print(f"the head move to {yaw:g} degrees failed (try {attempt}): {exc}", file=sys.stderr, flush=True)
            sleep(1.0)
    return False


def run_survey(move, grab, post_frame, finish, held, yaws, pitch=0.0, settle_s=2.0, sleep=time.sleep):
    """Move through the yaws, send one picture per stop, then ask Home what it saw.

    move(yaw, pitch) turns the head and returns where it ended up. grab() returns JPEG bytes or None. post_frame(jpeg, yaw,
    pitch) returns the HTTP status, 0 when Home is unreachable. finish() returns Home's reply dict or None. held() says the
    robot is lifted or lying down: then no move is made and a picture taken in the hand is dropped.

    settle_s waits out each move before the picture. It stays above handling_watch.OWN_MOTION_HOLD_S (1.5 s), because the
    carry watch ignores its sensor for that long after the robot's own move and would otherwise read the settling as a lift.
    """
    sent = failures = missed = 0
    stopped = None
    reply = None
    for yaw in yaws:
        if held():
            stopped = "lifted"
            break
        if not _turned(move, yaw, pitch, sleep):
            missed += 1
            if missed >= 3:
                stopped = "move"
                break
            continue
        missed = 0
        sleep(settle_s)
        if held():
            stopped = "lifted"
            break
        jpeg = grab()
        if jpeg is None:
            continue
        status = post_frame(jpeg, yaw, pitch)
        if status == 403:
            stopped = "off"
            break
        if status == 404:
            stopped = "unsupported"
            break
        if status != 200:
            failures += 1
            if failures >= 3:
                stopped = "home"
                break
            continue
        failures = 0
        sent += 1
    if stopped is None and not sent:
        stopped = "no_pictures"
    if stopped is None:
        reply = finish()
        if reply is None:
            stopped = "home"
    if stopped is not None:
        return {"stopped": stopped, "sent": sent}
    result = {"stopped": None, "sent": sent, "verdict": reply.get("verdict"), "name": reply.get("place_name")}
    if reply.get("say"):
        result["say"] = reply["say"]
    return result


def save_say(result, path):
    """Turn Home's spoken line into a sound file, so the printed result and the log never hold the words or the audio."""
    say = result.pop("say", None)
    if not isinstance(say, dict) or not say.get("audio_wav_b64"):
        return
    try:
        audio = base64.b64decode(say["audio_wav_b64"], validate=True)
        with open(path, "wb") as out:
            out.write(audio)
    except (ValueError, TypeError, OSError):
        if os.path.exists(path):
            os.remove(path)
        return
    result["say"] = {"file": path, "ask": bool(say.get("ask"))}


def describe(result):
    """One line for the log: how many pictures went up and what Home made of them."""
    name = result.get("name") or "an unnamed place"
    sent = result.get("sent", 0)
    if result.get("stopped"):
        return f"survey stopped {result['stopped']} after {sent} pictures ({name})"
    return f"survey sent {sent} views of {name} ({result.get('verdict') or 'unknown'})"


class Trigger:
    """When a look-around is due: once per carry that settled, and now and then while idle.

    note_held(now, held) feeds the carry watch's reading. due(now, quiet_for) answers with why a survey may start now, or
    None. done(now, result) records how it ended. idle_due(now) covers the case where nobody ever carried the robot.
    """

    TRIES = 3      # a survey that keeps failing is tried this often per carry, then left alone

    def __init__(self, settle_s=10.0, quiet_s=20.0, idle_every_s=6 * 3600.0, retry_s=30.0):
        self.settle_s, self.quiet_s, self.idle_every_s, self.retry_s = settle_s, quiet_s, idle_every_s, retry_s
        self.held = False
        self.pending = False       # carried, and not yet looked around
        self.settled_at = None     # monotonic time the robot last came to rest
        self.retry_at = 0.0
        self.failures = 0
        self.unsupported = False   # this Home has no place memory: never ask again
        self.idle_at = None        # monotonic time the last survey ended

    def note_held(self, now, held):
        if held:
            self.pending, self.failures, self.retry_at = True, 0, 0.0
        elif self.held:
            self.settled_at = now  # only the moment it was put down, not every reading after
        self.held = bool(held)

    def due(self, now, quiet_for=0.0):
        """Why a survey may start now ("set_down"), or None."""
        if self.unsupported or self.held or not self.pending or self.settled_at is None:
            return None
        if now - self.settled_at < self.settle_s or quiet_for < self.quiet_s or now < self.retry_at:
            return None
        return "set_down"

    def idle_due(self, now):
        """True when an idle robot should look around again."""
        if self.unsupported:
            return False
        return self.idle_at is None or now - self.idle_at >= self.idle_every_s

    def done(self, now, result):
        self.idle_at = now
        stopped = result.get("stopped")
        self.unsupported = stopped == "unsupported"
        if stopped in ("home", "no_pictures", "move"):
            self.failures += 1
            self.retry_at = now + self.retry_s
            self.pending = self.failures < self.TRIES
        else:
            self.pending = stopped == "lifted"
