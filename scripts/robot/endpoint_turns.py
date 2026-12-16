"""Shared proof helpers: switch Pollen's app to an endpoint and count typed turns it answers (used by verify-app-endpoint and verify-brain-switch).

Run with the host's Python (host/.venv or the deployed venv): needs maipai_body.bodies.reachy_mini.app_endpoint.
"""
import contextlib
import json
import os
import time
import urllib.request

from maipai_body.bodies.reachy_mini import app_endpoint as ae

QUESTIONS = ["Say the word pineapple.", "What is two plus three?", "Name a color."]


def connected(robot, timeout_s=40.0):
    """Seconds until the app reports its backend connected, or None."""
    began = time.monotonic()
    while time.monotonic() - began < timeout_s:
        if ae._call(robot, "conversation.status", {}).get("backend_connected"):
            return round(time.monotonic() - began, 1)
        time.sleep(1)  # noqa: S101 - a proof script, not product code
    return None


def switch(robot, endpoint, front_host="127.0.0.1", front_port=ae.FRONT_PORT):
    """Switch and wait for the connection; returns (seconds, endpoint now)."""
    began = time.monotonic()
    now = ae.set_endpoint(robot, endpoint, front_host=front_host, front_port=front_port)
    ok = connected(robot)
    return (round(time.monotonic() - began, 1) if ok is not None else None), now["endpoint"]


def replies(robot, turns=3, wait_s=30):
    """Type `turns` questions through the app's say and count the final assistant transcripts that are not failure lines."""
    got = 0
    for text in QUESTIONS[:turns]:
        before = len(ae._call(robot, "conversation.history", {})["events"])
        try:
            ae._call(robot, "conversation.say", {"text": text})
        except ae.AppEndpointError:
            continue
        end = time.monotonic() + wait_s
        while time.monotonic() < end:
            time.sleep(1)  # noqa: S101
            new = ae._call(robot, "conversation.history", {})["events"][before:]
            lines = [e["params"]["text"] for e in new if e["method"] == "conversation.transcript" and e["params"].get("role") == "assistant" and e["params"].get("final")]
            if lines:
                if "trouble responding" not in lines[-1].lower():
                    got += 1
                break
        time.sleep(3)  # let the spoken reply finish before the next question
    return got


QUIET_MARKER = os.path.expanduser("~/.local/state/reachy-quiet-until")


def quiet_window_active(now=None, lead_s=480):
    """True from 8 minutes before the owner's quiet window starts until it ends (the marker holds START and END as epoch seconds)."""
    try:
        start, end = (int(x) for x in open(QUIET_MARKER).read().split()[:2])
    except (OSError, ValueError):
        return False
    now = time.time() if now is None else now
    return start - lead_s <= now <= end


def _volume(robot, value=None):
    url = f"http://{robot}:8000/api/volume/"
    if value is None:
        with urllib.request.urlopen(url + "current", timeout=5) as r:  # noqa: S310
            return int(json.loads(r.read())["volume"])
    req = urllib.request.Request(url + "set", json.dumps({"volume": int(value)}).encode(), {"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=5).read()  # noqa: S310
    return int(value)


@contextlib.contextmanager
def quiet(robot):
    """Hold the robot's volume at 0 while a proof types turns, and put the old level back even when the proof fails."""
    old = _volume(robot)
    _volume(robot, 0)
    try:
        yield old
    finally:
        _volume(robot, old)


def ensure_app(robot, name="reachy_mini_conversation_app", wait_s=90):
    """Start Pollen's conversation app when it is not running (call inside ``quiet``, so its wake sound is silent); True once its port answers."""
    def up():
        try:
            return bool(ae.get_endpoint(robot, timeout=3))
        except ae.AppEndpointError:
            return False

    if up():
        return True
    urllib.request.urlopen(urllib.request.Request(f"http://{robot}:8000/api/apps/start-app/{name}", b"", method="POST"), timeout=10).read()  # noqa: S310
    end = time.monotonic() + wait_s
    while time.monotonic() < end:
        if up():
            time.sleep(3)  # noqa: S101 - let the app finish connecting
            return True
        time.sleep(2)  # noqa: S101
    return False
