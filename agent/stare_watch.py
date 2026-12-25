"""Look to wake while the robot rests: watch the camera, print STARE on a held look and FACE 1 or FACE 0 for a face in view. Runs in the apps venv; never moves.

Usage: stare_watch.py low|medium|high
"""
import signal
import sys
import threading
import time

import home_body
import stare_feed


def main():
    level = sys.argv[1] if len(sys.argv) > 1 else "medium"
    stopping = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_args: stopping.set())
    home_body.acquire_media()
    from reachy_mini import ReachyMini

    camera = ReachyMini(connection_mode="localhost_only", log_level="ERROR").media
    told = {"present": None, "at": 0.0}

    def presence(present):
        # One line when a face comes or goes, and once a second while it holds: the agent's rest notice reads these, nothing else.
        now = time.monotonic()
        if present != told["present"] or now - told["at"] >= 1.0:
            told["present"], told["at"] = present, now
            print("FACE", 1 if present else 0, flush=True)

    feed = stare_feed.StareFeed(lambda: stare_feed.raw_picture(camera.get_frame()), stare_feed.default_worker,
                                lambda: print("STARE", flush=True), lambda: True, on_presence=presence)
    enabled = threading.Event()
    enabled.set()
    feed.run(enabled, lambda: level, stopping)


if __name__ == "__main__":
    main()
