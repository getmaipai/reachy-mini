"""HUM-97: while a television plays and the robot is not in a conversation, send Home short clips of what a person says about it.

Runs inside the wake word listener, which holds the microphone only then. The gates and the clip rules are
maipai_bot_host.speech.media_words.MediaWordsSender; this is the robot's glue: two small flag files written by the
agent service (the setting, and until when the robot's own speaker is busy) and the calls to Home on a worker thread.
Nothing is written to disk but those flags; no audio is kept or logged.
"""
import json
import os
import queue
import sys
import threading
import time
import urllib.error
import urllib.request

KIT = os.path.expanduser("~/maipai-agent")
ON_FLAG = os.path.join(KIT, "follow-reactions")
SPEAKING = os.path.join(KIT, "speaking-until")
PATH = "/api/devices/me/media-words"


def set_enabled(on):
    """Keep robot.follow_reactions across restarts: the file exists only while it is on."""
    if on:
        with open(ON_FLAG, "w") as f:
            f.write("1")
    elif os.path.exists(ON_FLAG):
        os.remove(ON_FLAG)


def mark_speaking(seconds):
    """The robot's speaker is busy for this long; the listener drops what it hears meanwhile."""
    try:
        with open(SPEAKING, "w") as f:
            f.write(str(time.time() + seconds))
    except OSError:
        pass          # no kit folder: nothing is listening either


def _speaking():
    try:
        with open(SPEAKING) as f:
            return time.time() < float(f.read())
    except (OSError, ValueError):
        return False


class Home:
    """The two calls to Home, signed in as this robot."""

    def __init__(self):
        import home_client
        import home_pair
        self.voice, self.pair = home_client.HomeVoice(), home_pair

    def call(self, wav=None):
        """(status, body). wav=None asks whether to listen; otherwise it sends one clip."""
        base = self.voice.base
        headers = {"Origin": base, "Cookie": self.voice.sign_in()}
        if wav is not None:
            headers["Content-Type"] = "audio/wav"
        request = urllib.request.Request(base + PATH, data=wav, method="GET" if wav is None else "POST", headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=5, context=self.pair.ssl_context()) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 401:
                self.voice.cookie = None      # the sign-in ran out: the next call signs in again
            return exc.code, b""


class Words:
    """Offer every microphone block here. Off (the default) it does nothing at all."""

    def __init__(self, sender=None, home=Home):
        self.sender, self.make_home = sender, home
        self.on = False
        self.checked = 0.0
        self.jobs = queue.Queue(maxsize=1)
        self.busy = False
        self.down_since = None      # monotonic time of the first failed call of an outage
        self.missed = 0

    def block(self, samples, rate=16000):
        now = time.monotonic()
        if now - self.checked >= 1.0:
            self.checked = now
            on = os.path.exists(ON_FLAG)
            if on != self.on or (on and not hasattr(self, "home")):
                self.on = on
                self._switch(on)
        if not self.on or self.sender is None:
            return
        if not self.busy and self.sender.should_ask(now):
            self._queue(None)
        clip = self.sender.offer(samples, rate, now, robot_speaking=_speaking())
        if clip is not None:
            self._queue(clip)

    def _switch(self, on):
        if on and (self.sender is None or not hasattr(self, "home")):
            try:
                from maipai_bot_host.speech.media_words import MediaWordsSender
                self.sender = MediaWordsSender()
                self.home = self.make_home()
                threading.Thread(target=self._work, daemon=True).start()
            except Exception as exc:
                print(f"cannot follow reactions ({type(exc).__name__}); run install.sh again", file=sys.stderr, flush=True)
                return
        if self.sender is not None:
            self.sender.set_enabled(on)

    def _queue(self, wav):
        try:
            self.jobs.put_nowait(wav)
            self.busy = True
        except queue.Full:
            pass

    def _work(self):
        while True:
            self.run_one(self.jobs.get())

    def run_one(self, wav):
        """One call to Home. A failure is logged once per outage (with the time and how long the call waited), and the end of it once."""
        began = time.monotonic()
        try:
            status, body = self.home.call(wav)
            if wav is None:
                self.sender.asked(status == 200 and json.loads(body).get("listen") is True, time.monotonic())
            else:
                self.sender.answered(status, time.monotonic())
            if self.down_since is not None:
                print(f"{time.strftime('%H:%M:%S')} Home answered again after {time.monotonic() - self.down_since:.0f} s; "
                      f"{self.missed} asks were missed", file=sys.stderr, flush=True)
                self.down_since, self.missed = None, 0
        except Exception as exc:
            if wav is None:
                self.sender.asked(False, time.monotonic())
            self.missed += 1
            if self.down_since is None:
                self.down_since = began
                print(f"{time.strftime('%H:%M:%S')} could not reach Home to follow a reaction ({type(exc).__name__} after "
                      f"{time.monotonic() - began:.1f} s); check that Home is on. This is logged once until Home answers again.",
                      file=sys.stderr, flush=True)
        finally:
            self.busy = False
