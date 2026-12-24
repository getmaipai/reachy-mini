"""A light link watchdog for the robot: check the gateway and the brain computer, log each result, recover Wi-Fi if the gateway stays gone.

The state machine is shared by every bot: maipai_bot_host.link.watchdog. This file gives it this robot's seam: the two NetworkManager
commands (`nmcli device reconnect wlan0`, then `nmcli connection up <saved name>`) and the AGENT_* settings.

Every AGENT_LINK_INTERVAL_S (30) it pings the default gateway and, when AGENT_BRAIN_ADDRESS is set, the brain computer, and logs one line.
If the gateway stays unreachable for AGENT_LINK_FAIL_S (120) it runs the reconnect. If it is still unreachable AGENT_LINK_FAIL_S after that
and AGENT_WIFI_FALLBACK names a saved connection, it runs the fallback. After any action it waits AGENT_LINK_COOLDOWN_S (600) before another,
and it stands down (and logs it) as soon as the gateway answers again. It never scans, roams or changes access points on its own
(lessons NW1, DL-10). AGENT_LINK_DRY=1 logs the actions and runs `true` instead (used by the proof on the robot).
"""
import os
import threading
import time

from maipai_bot_host.link.watchdog import LinkWatchdog as _LinkWatchdog
from maipai_bot_host.link.watchdog import default_gateway, ping_ok, run_command  # noqa: F401  (the agent and its tests read these here)


def _setting(name, default, cast=float):
    raw = os.environ.get(name, "").strip()
    try:
        return cast(raw) if raw else default
    except ValueError:
        return default


class LinkWatchdog(_LinkWatchdog):
    def __init__(self, *, device="wlan0", **kw):
        kw.setdefault("reconnect_argv", ["nmcli", "device", "reconnect", device])
        kw.setdefault("fallback_argv", lambda name: ["nmcli", "connection", "up", name])
        kw.setdefault("brain_source", lambda: os.environ.get("AGENT_BRAIN_ADDRESS", kw.get("brain", "")))
        kw.setdefault("fallback_setting", "AGENT_WIFI_FALLBACK")
        super().__init__(**kw)


def start(log, env=os.environ):
    """Start the watchdog in a daemon thread (called by agent_service). AGENT_LINK_WATCHDOG=0 turns it off."""
    if _setting("AGENT_LINK_WATCHDOG", 1, int) == 0:
        return None
    dog = LinkWatchdog(log=log, brain=env.get("AGENT_BRAIN_ADDRESS", "").strip(), fallback=env.get("AGENT_WIFI_FALLBACK", "").strip(),
                       fail_s=_setting("AGENT_LINK_FAIL_S", 120.0), cooldown_s=_setting("AGENT_LINK_COOLDOWN_S", 600.0),
                       dry=_setting("AGENT_LINK_DRY", 0, int) == 1)
    interval = _setting("AGENT_LINK_INTERVAL_S", 30.0)

    def loop():
        while True:
            try:
                dog.tick()
            except Exception as ex:  # never let the watchdog stop the kit
                log(f"link watchdog error: {ex}")
            time.sleep(interval)

    thread = threading.Thread(target=loop, name="link-watchdog", daemon=True)
    thread.start()
    return thread
