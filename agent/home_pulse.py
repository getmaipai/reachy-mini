"""The robot's pulse for MaiPai Home: one small record (spec RobotPulse), full when something changes, a keepalive otherwise.

The logic is shared (``maipai_bot_host.pulse``): what to send, when, the keepalive and the last gasp. This file only says what
this robot can tell about itself, and puts a record on Home's pulse route with the robot's own sign-in. Every reader is cheap
(a file or a value already in memory), because the pulse reads them every two seconds. This robot does not know which room it
is in and has no dock, so it sends no place.
"""
import json
import urllib.error
import urllib.request

from maipai_bot_host import pulse as shared

import home_report

WIRELESS = "/proc/net/wireless"
STRONG_DBM, MEDIUM_DBM = -60.0, -72.0       # starting values for the three signal words


def power(record):
    """home_report.power_record as the pulse's power: this robot measures volts and no percent."""
    if not record:
        return None
    volts = record["volts"]
    on_battery = record["state"] != "plugged"
    flag = "critical" if on_battery and volts <= home_report.URGENT_VOLTS else "low" if record["state"] == "low" else "ok"
    return {"source": "battery" if on_battery else "plugged", "decivolts": int(round(volts * 10)), "flag": flag}


def posture(seen, holding=False):
    """Upright, tilted, on its side, held or falling, from the last handling report (motion, posture). None before the first one."""
    if not seen:
        return None
    motion, pose = (str(part or "").lower() for part in seen)
    if "fall" in motion:
        return "falling"
    if any(word in pose for word in ("side", "lying", "fallen", "down")):
        return "on_side"
    if holding:
        return "held"
    if "tilt" in pose or "lean" in pose:
        return "tilted"
    return "upright" if "upright" in pose else None


def signal(text):
    """strong, medium or weak from /proc/net/wireless, or None on a cable or when the file has no reading."""
    for line in (text or "").splitlines()[2:]:
        parts = line.split()
        try:
            level = float(parts[3].rstrip("."))
        except (IndexError, ValueError):
            continue
        return "strong" if level >= STRONG_DBM else "medium" if level >= MEDIUM_DBM else "weak"
    return None


def link(text):
    word = signal(text)
    return {"signal": word, "path": "home"} if word else None


def health(record):
    if not record or record.get("state") not in ("ok", "warn", "failed"):
        return None
    failing = [c["name"] for c in record.get("checks", ()) if c.get("state") in ("warn", "failed")]
    out = {"state": "fail" if record["state"] == "failed" else record["state"]}
    if failing:
        out["failing"] = failing
    return out


def _read(path):
    try:
        with open(path) as handle:
            return handle.read()
    except OSError:
        return ""


def seams(*, power_record, health_record, handling, asleep, talking, wireless=lambda: _read(WIRELESS)):
    """This robot's seams. ``handling`` returns the handling watch (or None when it is off)."""
    def seen():
        watch = handling()
        return getattr(watch, "_seen", None) if watch is not None else None

    def holding():
        return bool(getattr(handling(), "_was_holding", False))

    return shared.Seams(
        power=lambda: power(power_record()),
        posture=lambda: posture(seen(), holding()),
        activity=lambda: "asleep" if asleep() else "talking" if talking() else "awake",
        link=lambda: link(wireless()),
        health=lambda: health(health_record()),
    )


class Sender:
    """Puts each record on Home's pulse route with the robot's own sign-in (the same session rules as home_report.Reporter)."""

    def __init__(self, session, put=None, log=print):
        self.session = session
        self.log = log
        self._put = put or self._request

    def _request(self, body):
        import home_pair
        cookie = self.session.cookie or self.session.sign_in()
        target = self.session.ports.base_for("control")
        request = urllib.request.Request(f"{target}{shared.PULSE_PATH}", data=body, method="PUT", headers={
            "Content-Type": "application/json", "Origin": target, "Cookie": cookie})
        urllib.request.urlopen(request, timeout=8, context=home_pair.ssl_context()).close()

    def __call__(self, record):
        try:
            self._put(json.dumps(record).encode())
            self._said = False
            return True
        except (urllib.error.URLError, OSError) as exc:     # HTTPError is a URLError: it is handled below
            if isinstance(exc, urllib.error.HTTPError):
                return self._http_error(exc)
            if not getattr(self, "_said", False):
                self._said = True
                self.log("could not reach MaiPai Home for the pulse (it may be restarting); it is tried again, nothing to do.")
            return False

    def _http_error(self, exc):
        if exc.code in (401, 403):
            self.session.cookie = None              # sign in again on the next try
        if exc.code in (403, 404):
            # A Home from before the pulse refuses the route for a robot (403) or does not have it (404): ask rarely.
            raise shared.NoPulseRoute(f"this Home answered {exc.code} for the pulse route") from exc
        return False                                # 409: Home wants a full pulse, which the shared sender sends next


def start(session, robot_seams, stop_event, version=None, thread=None, log=print):
    """Run the shared sender on its own thread. Returns it, so a shutdown path can call ``last_gasp``."""
    import threading
    sender = shared.PulseSender(shared.Pulse(robot_seams, version=version), Sender(session, log=log), stop_event)
    (thread or threading.Thread)(target=sender.run, daemon=True, name="home-pulse").start()
    return sender
