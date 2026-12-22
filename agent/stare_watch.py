"""Look to wake while the robot rests: watch the camera, print STARE on a held look. Runs in the apps venv; never moves.

Usage: stare_watch.py low|medium|high
"""
import signal
import sys
import threading

import home_body
import stare_feed


def main():
    level = sys.argv[1] if len(sys.argv) > 1 else "medium"
    stopping = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_args: stopping.set())
    home_body.acquire_media()
    from reachy_mini import ReachyMini

    camera = ReachyMini(connection_mode="localhost_only", log_level="ERROR").media
    feed = stare_feed.StareFeed(lambda: stare_feed.raw_picture(camera.get_frame()), stare_feed.default_worker,
                                lambda: print("STARE", flush=True), lambda: True)
    enabled = threading.Event()
    enabled.set()
    feed.run(enabled, lambda: level, stopping)


if __name__ == "__main__":
    main()
