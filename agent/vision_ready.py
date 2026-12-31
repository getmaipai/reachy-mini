"""Blink while waking until the camera sees clearly (owner, 2026-12-31).

Two processes: the service (eyes) asks, the body helper (camera) answers, through two small files in /tmp."""
import os
import time

ASK = os.environ.get("AGENT_VISION_ASK_FILE", "/tmp/maipai-vision-ask")
CLEAR = os.environ.get("AGENT_VISION_CLEAR_FILE", "/tmp/maipai-vision-clear")
BLINK_S = 0.9          # one blink this often while waiting
GIVE_UP_S = 15.0       # a dark room or no camera: stop blinking anyway
SETTLED = 6.0          # two pictures this close in mean brightness: the camera's exposure has settled


def _read(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return ""


def _write(path, text):
    try:
        with open(path + ".new", "w") as f:
            f.write(text)
        os.replace(path + ".new", path)
    except OSError:
        pass                                     # the blinking then stops at GIVE_UP_S


class Waking:
    """The service's side: one for each wake."""

    def __init__(self, now):
        self.token = f"{os.getpid()} {time.monotonic_ns()}"
        self.until, self.next_blink = now + GIVE_UP_S, now
        _write(ASK, self.token)

    def done(self, now):
        return now >= self.until or _read(CLEAR) == self.token

    def blink(self, now):
        """True when a blink is due."""
        if now < self.next_blink:
            return False
        self.next_blink = now + BLINK_S
        return True


def watch(get_frame, stopping, dark_mean, pause=0.3):
    """The helper's side: answer each ask once a picture is lit and no longer changing."""
    answered, last = "", None
    while not stopping.wait(pause):
        token = _read(ASK)
        if not token or token == answered:
            last = None
            continue
        try:
            frame = get_frame()
            mean = None if frame is None else float(frame[::8, ::8].mean())
        except Exception:
            mean = None
        if mean is None or mean < dark_mean:
            last = None
            continue
        if last is not None and abs(mean - last) <= SETTLED:
            _write(CLEAR, token)
            answered = token
        last = mean
