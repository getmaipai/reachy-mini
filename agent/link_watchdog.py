"""A light link watchdog for the robot: check the gateway and the brain computer, log each result, recover Wi-Fi if the gateway stays gone.

Every AGENT_LINK_INTERVAL_S (30) it pings the default gateway and, when AGENT_BRAIN_ADDRESS is set, the brain computer, and logs one line.
If the gateway stays unreachable for AGENT_LINK_FAIL_S (120) it runs `nmcli device reconnect wlan0`. If it is still unreachable
AGENT_LINK_FAIL_S after that and AGENT_WIFI_FALLBACK names a saved connection, it runs `nmcli connection up <that name>`. After any action it
waits AGENT_LINK_COOLDOWN_S (600) before another, and it stands down (and logs it) as soon as the gateway answers again.
It never scans, roams or changes access points on its own (lessons NW1, DL-10): only these two named commands.
AGENT_LINK_DRY=1 logs the actions and runs `true` instead (used by the proof on the robot).
"""
import os
import subprocess
import threading
import time


def _setting(name, default, cast=float):
    raw = os.environ.get(name, "").strip()
    try:
        return cast(raw) if raw else default
    except ValueError:
        return default


def default_gateway():
    try:
        out = subprocess.run(["ip", "route", "show", "default"], capture_output=True, text=True, timeout=5).stdout.split()
        return out[out.index("via") + 1] if "via" in out else ""
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return ""


def ping_ok(address, timeout_s=2):
    if not address:
        return None
    try:
        return subprocess.run(["ping", "-c", "1", "-W", str(timeout_s), address], capture_output=True, timeout=timeout_s + 3).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def run_command(argv):
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=60).returncode
    except (OSError, subprocess.TimeoutExpired):
        return 1


class LinkWatchdog:
    """The state machine. Time, ping, command and log are injected so tests run it with a fake clock."""

    def __init__(self, *, clock=time.monotonic, ping=ping_ok, gateway=default_gateway, run=run_command, log=print,
                 brain="", fallback="", fail_s=120.0, cooldown_s=600.0, dry=False, device="wlan0"):
        self.clock, self.ping, self.gateway, self.run, self.log = clock, ping, gateway, run, log
        self.brain, self.fallback, self.fail_s, self.cooldown_s, self.dry, self.device = brain, fallback, fail_s, cooldown_s, dry, device
        self.down_since = None      # when the gateway first failed in this outage
        self.stage = 0              # 0 none, 1 reconnect done, 2 fallback done
        self.last_action_at = None

    def _act(self, label, argv):
        self.last_action_at = self.clock()
        self.log(f"link action: {label}: {' '.join(argv)}" + (" (dry run)" if self.dry else ""))
        rc = 0 if self.dry else self.run(argv)
        self.log(f"link action {label} finished (exit {rc})")

    def tick(self):
        now = self.clock()
        gw = self.gateway()
        gw_ok = self.ping(gw)
        brain = os.environ.get("AGENT_BRAIN_ADDRESS", self.brain).strip()
        brain_ok = self.ping(brain) if brain else None
        self.log(f"link gateway={gw or 'none'}:{'ok' if gw_ok else 'DOWN'} brain={'n/a' if brain_ok is None else ('ok' if brain_ok else 'DOWN')}")
        if gw_ok:
            if self.down_since is not None:
                self.log(f"link recovered after {now - self.down_since:.0f} s; standing down")
            self.down_since, self.stage = None, 0
            return
        if self.down_since is None:
            self.down_since = now
        down_for = now - self.down_since
        cooling = self.last_action_at is not None and now - self.last_action_at < self.cooldown_s
        if self.stage == 0 and down_for >= self.fail_s and not cooling:
            self.stage = 1
            self._act("reconnect", ["nmcli", "device", "reconnect", self.device])
        elif self.stage == 1 and down_for >= 2 * self.fail_s:
            if not self.fallback:
                self.log("link still down; no AGENT_WIFI_FALLBACK is set, so no further action")
                self.stage = 2
            else:
                self.stage = 2
                self._act("fallback", ["nmcli", "connection", "up", self.fallback])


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
