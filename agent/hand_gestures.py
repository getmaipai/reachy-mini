"""HUM-95: a wave greets back and an open palm holds the robot still. Off until Home turns on robot.hand_gestures.

While it is on and a face is in view, a thread takes a camera frame four times a second and asks Home for the hand
points (never more than one request out, nothing written or logged). The gesture rules are the shared
maipai_bot_host.presence.hand_gestures.HandGestureDetector. A gesture never does anything but those two moves.
"""
import json
import sys
import threading
import time
import urllib.error
import urllib.request

EVERY_S = 0.25
OFF_S = 60.0              # Home said no (403)
NOT_INSTALLED_S = 3600.0  # Home has no hand model


def post_hands(base, cookie, jpeg):
    """(status, body) from POST /api/devices/me/hands. Status 0 when Home cannot be reached."""
    import home_pair
    base = base.rstrip("/")
    request = urllib.request.Request(base + "/api/devices/me/hands", data=jpeg, method="POST",
                                     headers={"Content-Type": "image/jpeg", "Cookie": cookie, "Origin": base})
    try:
        with urllib.request.urlopen(request, timeout=3.0, context=home_pair.ssl_context()) as response:
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read() or b"{}")
        except ValueError:
            return exc.code, {}
    except (OSError, ValueError):
        return 0, {}


class HandFeed:
    def __init__(self, grab, post, detector, on_gesture, eligible, clock=time.monotonic):
        self.grab, self.post, self.detector = grab, post, detector
        self.on_gesture, self.eligible, self.clock = on_gesture, eligible, clock
        self.blocked_until = 0.0

    def step(self, on):
        """One tick: at most one frame out and its answer in."""
        self.detector.enabled = on
        now = self.clock()
        if not on or now < self.blocked_until or not self.eligible():
            self.detector.step(now, [])      # forget any half-made gesture
            return
        jpeg = self.grab()
        if not jpeg:
            return
        status, body = self.post(jpeg)
        if status == 403:
            self.blocked_until = self.clock() + OFF_S
        elif status == 503 and body.get("code") == "not_installed":
            self.blocked_until = self.clock() + NOT_INSTALLED_S
        elif status == 200:
            hands = [[(x, y) for x, y in hand["points"]] for hand in body.get("hands", [])]
            for gesture in self.detector.step(self.clock(), hands):
                self.on_gesture(gesture.value)

    def run(self, enabled, stopping):
        while not stopping.wait(EVERY_S):
            try:
                self.step(enabled.is_set())
            except Exception as exc:      # one bad answer never ends the feature
                print(f"hand gestures stopped for a moment ({type(exc).__name__})", file=sys.stderr, flush=True)
                stopping.wait(OFF_S)
