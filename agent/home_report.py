"""What the robot tells MaiPai Home about itself: activity, power and health, in the shape of the shared RobotState record.

The one definition is commons: the frame (maipai_bot_host.link.state_frame), the power and health records (power_panel.reading_from,
health_record.record_from and measurements_raw), the computer's own numbers (system_reading.System) and the sender
(link.state.StateReporter). This file holds what is this robot's: its voltage curve (one measured discharge, 2026-12-20), its limits
and its sign-in. There is no battery percentage and no fan reading on this robot, so neither is sent; the time left is a guess from
the voltage and is marked estimated.
"""
import os
from maipai_bot_host import mind_tap
import threading
import urllib.request
import time

from maipai_bot_host import health_record as _health
from maipai_bot_host import identity
from maipai_bot_host import power_panel
from maipai_bot_host.link import state_frame
from maipai_bot_host.link.state import StateReporter
from maipai_bot_host.system_reading import System  # noqa: F401  (agent_service reads it here)

EVERY_S = 10.0              # Home calls health unknown after 45 s and restarts the battery hold after 60 s
STALE_S = 60.0              # an older power reading says nothing
WARN_VOLTS, URGENT_VOLTS = 6.3, 6.0      # warn sits at the governor's own low mark (governed_daemon.LOW_V), so Home warns as the pack goes low
CPU_WARN_C, CPU_FAILED_C = 75.0, 85.0       # starting values: the processor slows itself near 80
# (volts, minutes left) from one discharge run; above the last point the time is "at least"
CURVE = ((6.0, 7), (6.1, 12), (6.2, 30), (6.3, 50), (6.4, 60))
_LIMITS = {"temp_warn_c": CPU_WARN_C, "temp_failed_c": CPU_FAILED_C}
_mind_records = {}

# The shared health record carries motor temperatures only for a bot that declares the capability, so the agent says who it is.
if not identity.declared_capabilities():
    identity.configure(identity.BotIdentity(command="reachy-mini", api_prefix="/api/reachy-mini", settings_port_env="AGENT_SETTINGS_PORT",
                                            capabilities=frozenset({"motor_temperature"})))


def _mind_record(kind, value):
    now = time.monotonic()
    prior, sent = _mind_records.get(kind, (None, -float("inf")))
    if value != prior or now - sent >= 5.0:
        mind_tap.event("sense", kind, str(value), reason="changed" if value != prior else "5 second refresh")
        _mind_records[kind] = (value, now)


def power_record(data, now):
    """The RobotPower record from the voltage reading {state, volts, at}, or None when there is no fresh one."""
    try:
        raw = {"state": data["state"], "volts": float(data["volts"]), "updated_at": float(data["at"]),
               "warn_volts": WARN_VOLTS, "urgent_volts": URGENT_VOLTS}
    except (KeyError, TypeError, ValueError):
        return None
    record = power_panel.reading_from(raw, now, CURVE, stale_s=STALE_S)
    return None if record["state"] == "unknown" else record


def health_record(power, system, motors, now):
    """The RobotHealth record: what `system` measured (cpu_temp, cpu, memory, disk), the stuck motors and the power."""
    raw = _health.measurements_raw(power, system, motors, now, warn_volts=WARN_VOLTS, urgent_volts=URGENT_VOLTS, **_LIMITS)
    return _health.record_from(raw, power, now, power_measured=False, **_LIMITS)


CAPABILITIES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "capabilities.txt")   # one name per line; the check reads the same file
DEPLOYED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "DEPLOYED")   # the stamp scripts/agent-deploy.sh writes beside the kit


def agent_version(path=None):
    """The commit the kit was deployed from, read from its DEPLOYED stamp ("abc1234", or "abc1234-dirty" for an unsaved tree).
    None when there is no stamp or no commit in it: the report then sends nothing and Home says "not reported"."""
    try:
        with open(path or DEPLOYED) as handle:
            fields = dict(part.split("=", 1) for part in handle.read().split() if "=" in part)
    except OSError:
        return None
    commit = fields.get("commit", "")
    if not commit or commit == "unknown":
        return None
    return commit + ("-dirty" if fields.get("dirty") == "1" else "")


def name_head_on(setting_value, models_dir):
    """Whether the name head runs: AGENT_SOFT_WORD_HEAD 0 turns it off, 1 asks for it, unset (-1) runs it exactly when models/reachy_name.onnx
    is installed. Without the model file it never runs, because the listener would exit (so asking for it with no model stays off)."""
    if setting_value == 0:
        return False
    return os.path.isfile(os.path.join(models_dir, "reachy_name.onnx"))


def soft_word_mode(mode_setting, head_setting, models_dir):
    """How the robot hears its name while asleep: "off", "shadow" (the name head scores and logs, wakes nothing), "on" (the name head
    wakes) or "words" (no model: a burst of speech wakes it quietly and Home reads the words; Home's robot.wake.soft_word still has to be on).

    AGENT_SOFT_WORD_MODE names the mode; "off" and the older AGENT_SOFT_WORD_HEAD=0 turn it off. With no name model installed everything
    else is "words", so a bare install hears its name without training. With the model, unset means "shadow" (a head wakes nobody until it
    has been watched) or "on" when AGENT_SOFT_WORD_HEAD=1.
    """
    mode = str(mode_setting or "").strip().lower()
    if mode in ("off", "words"):
        return mode
    if head_setting == 0:
        return "off"
    if not name_head_on(head_setting, models_dir):
        return "words"
    if mode in ("shadow", "on"):
        return mode
    return "on" if head_setting == 1 else "shadow"


def declared_capabilities(eyes_ok, path=None, soft_word=False):
    """The capability names this robot declares to Home: the kit list, plus face_display only while the eyes board answers (it is
    optional hardware). None when the list cannot be read: Home then treats the robot's capabilities as unknown, never as none."""
    try:
        with open(path or CAPABILITIES) as handle:
            names = {line.split("#", 1)[0].strip() for line in handle}
    except OSError:
        return None
    names.discard("")
    if not soft_word:
        names.discard("wake_soft_word")     # declared only while the robot really hears its name (the head or the words route), so Home never counts on a word it cannot hear
    if eyes_ok:
        names.add("face_display")
    return sorted(names)


def thermal_state(shed=None):
    """The heat block Home reads: the level name, the temperature, the vision rate and whether it is a fault.
    None when nothing was measured, so the frame leaves the part out."""
    import thermal_shed

    try:
        state = (shed or thermal_shed.SHED).state
    except Exception:
        return None
    return state.as_frame() if state.temp_c is not None or state.fault else None


def frame(asleep, reconnecting, talking, voice, power, health, daemon_version=None, capabilities=None, thermal=None):
    """One state frame. muted: this robot has no mute. tracking: it follows a face only during a conversation.
    asleep None means still starting; a talking robot with no known voice state is listening. A part not measured is left out.
    thermal is handed in as a ThermalState; left out, it is read from the shared governor (thermal_shed.SHED)."""
    body = state_frame.build_frame(
        connected=asleep is not None, resting=bool(asleep), in_turn=bool(talking), turn_state=voice, muted=False, tracking=bool(talking),
        reconnecting=bool(reconnecting), default_turn="listening", power=power or {"state": "unknown"}, health=health or {},
        null_battery=False, app_version=agent_version(), daemon_version=daemon_version, capabilities=capabilities)
    if power:
        _mind_record("power", " ".join(f"{k}={v}" for k, v in power.items()))
    if health:
        _mind_record("health", str(health.get("state", "unknown")))
    heat = thermal if thermal is not None else thermal_state()
    if heat:
        body["thermal"] = heat
    for missing, keys in ((not power, ("power", "on_battery", "battery_level")), (not health, ("health",))):
        if missing:
            for key in keys:
                body.pop(key, None)
    return body


class Reporter:
    """Sends the state frame every EVERY_S on its own thread, with the agent's own sign-in to Home."""

    def __init__(self, session, snapshot, log=print, every=EVERY_S):
        self.session = session
        self.stopped = threading.Event()
        self._reporter = StateReporter(lambda: ("", ""), self.stopped, snapshot, threading.Event(), interval_s=every,
                                       put=self._put, on_auth_failure=self._sign_in_again, log=log)

    def start(self):
        threading.Thread(target=self._reporter.run, daemon=True, name="home-report").start()

    def stop(self):
        self.stopped.set()

    def _sign_in_again(self):
        self.session.cookie = None

    def _put(self, body):
        import home_pair
        cookie = self.session.cookie or self.session.sign_in()
        target = self.session.ports.base_for("control")
        request = urllib.request.Request(f"{target}/api/devices/me/state", data=body, method="PUT", headers={
            "Content-Type": "application/json", "Origin": target, "Cookie": cookie})
        urllib.request.urlopen(request, timeout=8, context=home_pair.ssl_context()).close()
