"""What the robot tells MaiPai Home about itself: activity, power and health, in the shape of the shared RobotState record.

Home uses it to answer "how's your battery?" and to speak up about a low battery. Only measured things are sent; a part that
cannot be read is left out, never filled in. The time left is a guess from the voltage (one measured discharge, 2026-12-20) and
is marked estimated. There is no battery percentage and no fan reading on this robot, so neither is sent.
"""
import json
import shutil
import threading
import time
import urllib.error
import urllib.request

EVERY_S = 10.0              # Home calls health unknown after 45 s and restarts the battery hold after 60 s
STALE_S = 60.0              # an older power reading says nothing
WARN_VOLTS, URGENT_VOLTS = 6.1, 6.0
CPU_WARN_C, CPU_FAILED_C = 75.0, 85.0       # starting values: the processor slows itself near 80
# (volts, minutes left) from one discharge run; above the last point the time is "at least"
CURVE = ((6.0, 7), (6.1, 12), (6.2, 30), (6.3, 50), (6.4, 60))
TEMP_FILE = "/sys/class/thermal/thermal_zone0/temp"
MEMINFO, STAT = "/proc/meminfo", "/proc/stat"


def _iso(seconds):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(seconds))


def minutes_left(volts):
    """(minutes, is_floor) for a voltage on battery."""
    volts = round(volts, 2)
    if volts >= CURVE[-1][0]:
        return CURVE[-1][1], volts > CURVE[-1][0]
    low_v, low_m = CURVE[0]
    for high_v, high_m in CURVE[1:]:
        if volts < high_v:
            part = max(0.0, volts - low_v) / (high_v - low_v)
            return int(round(low_m + part * (high_m - low_m))), False
        low_v, low_m = high_v, high_m
    return low_m, False


def power_record(data, now):
    """The RobotPower record from the voltage reading, or None when there is no fresh one."""
    try:
        state, volts, at = data["state"], float(data["volts"]), float(data["at"])
    except (KeyError, TypeError, ValueError):
        return None
    if state not in ("plugged", "battery", "low") or now - at > STALE_S:
        return None
    record = {"state": state, "volts": volts, "warn_volts": WARN_VOLTS, "urgent_volts": URGENT_VOLTS, "updated_at": _iso(at)}
    if state != "plugged":
        left, floor = minutes_left(volts)
        record.update(minutes_left=left, minutes_left_is_floor=floor, estimated=True)
    return record


def activity(asleep, reconnecting, talking, voice):
    if asleep is None:
        return "starting"
    if reconnecting:
        return "reconnecting"
    if talking:
        return voice if voice in ("listening", "thinking", "speaking") else "listening"
    return "sleeping" if asleep else "idle"


def _check(name, state, message, advice=""):
    return {"name": name, "state": state, "message": message, "advice": advice}


def _level(value, warn, failed):
    return "failed" if value >= failed else "warn" if value >= warn else "ok"


def _power_check(power):
    if power is None:
        return _check("power", "unknown", "The voltage could not be read.")
    if power["state"] == "plugged":
        return _check("power", "ok", "Plugged in.")
    volts = round(power["volts"], 2)
    state = "failed" if volts <= URGENT_VOLTS else "warn" if volts <= WARN_VOLTS or power["state"] == "low" else "ok"
    return _check("power", state, f"{volts:.1f} volts, on battery.", "" if state == "ok" else "Plug it in.")


def health_record(power, system, motors, now):
    """The RobotHealth record: what `system` measured (cpu_temp, cpu, memory, disk), the stuck motors and the power."""
    checks = [_power_check(power)]
    if motors:
        names = ", ".join(m.replace("_", " ") for m in motors)
        checks.append(_check("motors", "failed", f"A motor reports a fault: {names}.", "Power the robot off for two minutes, then on."))
    else:
        checks.append(_check("motors", "ok", "No motor reports a fault."))
    temperatures = []
    temp = system.get("cpu_temp")
    if temp is not None:
        level = _level(temp, CPU_WARN_C, CPU_FAILED_C)
        temperatures.append({"name": "processor", "celsius": temp, "state": level})
        checks.append(_check("temperature", level, f"The processor is at {temp:.0f} degrees.",
                             "" if level == "ok" else "Move it out of the sun and give it room to breathe."))
    for name, warn, failed, advice in (("disk", 90, 97, "Remove old logs or files from the robot."),
                                       ("memory", 90, 97, "Restart the robot.")):
        value = system.get(name)
        if value is not None:
            level = _level(value, warn, failed)
            checks.append(_check(name, level, f"The {name} is {value:.0f} percent full.", "" if level == "ok" else advice))
    states = [c["state"] for c in checks]
    overall = next((s for s in ("failed", "warn", "ok") if s in states), "unknown")
    record = {"state": overall, "power": power or {"state": "unknown"}, "temperatures": temperatures, "checks": checks,
              "updated_at": _iso(now)}
    for key, field in (("cpu", "cpu_percent"), ("memory", "memory_percent"), ("disk", "disk_percent")):
        if system.get(key) is not None:
            record[field] = system[key]
    return record


class System:
    """Processor temperature and load, memory and disk. A reading this computer does not offer is left out."""

    def __init__(self, temp=TEMP_FILE, meminfo=MEMINFO, stat=STAT, disk="/"):
        self.temp, self.meminfo, self.stat, self.disk = temp, meminfo, stat, disk
        self.seen = None            # (busy, total) processor ticks at the last read

    def read(self):
        found = {}
        for key, fn in (("cpu_temp", self._temp), ("cpu", self._cpu), ("memory", self._memory), ("disk", self._disk)):
            try:
                value = fn()
            except (OSError, ValueError, KeyError, IndexError, ZeroDivisionError):
                continue
            if value is not None:
                found[key] = round(value, 1)
        return found

    def _temp(self):
        with open(self.temp) as f:
            return int(f.read()) / 1000.0

    def _cpu(self):
        with open(self.stat) as f:
            ticks = [int(n) for n in f.readline().split()[1:]]
        busy, total = sum(ticks) - sum(ticks[3:5]), sum(ticks)          # idle and waiting for the disk are not busy
        before, self.seen = self.seen, (busy, total)
        if before is None:
            return None
        return 100.0 * (busy - before[0]) / (total - before[1])

    def _memory(self):
        with open(self.meminfo) as f:
            values = {line.split(":")[0]: int(line.split()[1]) for line in f}
        return 100.0 * (1 - values["MemAvailable"] / values["MemTotal"])

    def _disk(self):
        usage = shutil.disk_usage(self.disk)
        return 100.0 * usage.used / (usage.used + usage.free)


def frame(activity, talking, power, health):
    """One state frame. muted: this robot has no mute. tracking: it follows a face only during a conversation."""
    body = {"activity": activity, "muted": False, "tracking": bool(talking)}
    if power:
        body["power"] = power
        body["on_battery"] = power["state"] != "plugged"
    if health:
        body["health"] = health
    return body


def send(body, put):
    """PUT one frame. A hub older than the health record refuses it (400), so the frame goes again without the new keys."""
    try:
        put(json.dumps(body).encode())
    except urllib.error.HTTPError as exc:
        if exc.code != 400 or not ("power" in body or "health" in body):
            raise
        put(json.dumps({k: v for k, v in body.items() if k not in ("power", "health", "on_battery")}).encode())


class Reporter:
    """Sends the state frame every EVERY_S on its own thread, with its own sign-in. A failure is logged once, not every time."""

    def __init__(self, session, snapshot, log=print, every=EVERY_S):
        self.session, self.snapshot, self.log, self.every = session, snapshot, log, every
        self.said = ""
        self.stopped = threading.Event()

    def start(self):
        threading.Thread(target=self._run, daemon=True, name="home-report").start()

    def stop(self):
        self.stopped.set()

    def _put(self, body):
        import home_pair
        cookie = self.session.cookie or self.session.sign_in()
        target = self.session.ports.base_for("control")
        request = urllib.request.Request(f"{target}/api/devices/me/state", data=body, method="PUT", headers={
            "Content-Type": "application/json", "Origin": target, "Cookie": cookie})
        urllib.request.urlopen(request, timeout=8, context=home_pair.ssl_context()).close()

    def once(self):
        try:
            send(self.snapshot(), self._put)
            self.said = ""
        except Exception as exc:
            if isinstance(exc, urllib.error.HTTPError) and exc.code in (401, 403):
                self.session.cookie = None
            if str(exc) != self.said:
                self.said = str(exc)
                self.log(f"could not tell MaiPai Home how the robot is ({exc}); check that Home is on. It is tried again.")

    def _run(self):
        while not self.stopped.is_set():
            self.once()
            self.stopped.wait(self.every)
