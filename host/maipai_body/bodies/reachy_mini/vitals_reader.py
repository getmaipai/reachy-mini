"""Turn the robot's raw command text into a VitalsSample, with no I/O and no clock of its own.

The host polls the unit over one ssh call that prints every reading as an ``== name`` block, so
``SAMPLE_COMMAND`` is the whole collection step and ``split_blocks`` reads its output back. Each
block is parsed by a small pure function here; garbled or empty text leaves that field ``None``,
which is how the sample says "unknown" without confusing it for zero.
"""

from __future__ import annotations

import json
import re
from typing import Any

from .vitals import VitalsSample

# The blocks SAMPLE_COMMAND prints, in print order. Names match the keys parse_sample reads.
BLOCK_KEYS = (
    "vcgencmd_temp",
    "throttled",
    "fan",
    "uptime",
    "nmcli",
    "daemon_state",
    "power_supply",
)

_READINGS = (
    'vcgencmd measure_temp 2>/dev/null || true',
    'vcgencmd get_throttled 2>/dev/null || true',
    'cat /sys/class/hwmon/hwmon*/fan1_input 2>/dev/null | head -n 1 || true',
    'cat /proc/uptime 2>/dev/null || true',
    'nmcli -t -f ACTIVE,SSID,SIGNAL,BSSID dev wifi 2>/dev/null || true',
    'curl -s --max-time 3 http://127.0.0.1:8000/api/state/full || true',
    'cat /sys/class/power_supply/*/capacity 2>/dev/null || true',
)

# One remote shell string: a marker print in front of every reading, in BLOCK_KEYS order, and each
# command guarded so a missing tool costs only its own block, never the rest.
SAMPLE_COMMAND = "; ".join(
    f'printf "== {key}\\n"; {reading}' for key, reading in zip(BLOCK_KEYS, _READINGS)
)

_BLOCK_START = re.compile(r"^==\s*(\S+)\s*$")
_TEMP = re.compile(r"([-+]?\d+(?:\.\d+)?)")
_HEX = re.compile(r"(?:0x)?([0-9a-fA-F]{1,8})\b")
_UPTIME_WORDS = (("days?", 86400), ("hours?", 3600), ("minutes?|mins?", 60))


def split_blocks(text: str) -> dict[str, str]:
    """Read ``== name`` blocks back into ``{name: body}``; blank lines around a body are dropped."""
    blocks: dict[str, str] = {}
    current = ""
    lines: list[str] = []
    source = (text or "").replace("\r\n", "\n")
    if not source.strip():
        return {}
    for line in source.split("\n"):
        marker = _BLOCK_START.match(line.strip())
        if marker:
            blocks[current] = "\n".join(lines).strip("\n")
            current = marker.group(1)
            lines = []
            continue
        lines.append(line)
    blocks[current] = "\n".join(lines).strip("\n")
    return blocks


def parse_sample(at: float, reachable: bool, outputs: dict[str, str]) -> VitalsSample:
    """Build one sample from raw command text keyed by block name. Missing keys are unknown."""
    texts = {key: _text(outputs.get(key)) for key in BLOCK_KEYS}
    daemon_state = _json_object(texts["daemon_state"])
    battery_pct, charger_present = _power_facts(texts["power_supply"], daemon_state)
    wifi_ap, wifi_rssi_dbm = _wifi(texts["nmcli"])
    return VitalsSample(
        at=at,
        reachable=reachable,
        awake=_awake(daemon_state),
        cpu_temp_c=_temp_c(texts["vcgencmd_temp"]),
        throttled_hex=_throttled_hex(texts["throttled"]),
        fan_rpm=_fan_rpm(texts["fan"]),
        wifi_rssi_dbm=wifi_rssi_dbm,
        wifi_ap=wifi_ap,
        uptime_s=_uptime_s(texts["uptime"]),
        battery_pct=battery_pct,
        charger_present=charger_present,
    )


def _text(value: Any) -> str:
    if value is None:
        return ""
    return value if isinstance(value, str) else str(value)


def _first_line(text: str) -> str:
    for line in text.splitlines():
        if line.strip():
            return line.strip()
    return ""


def _number(token: str) -> float | None:
    try:
        return float(token)
    except ValueError:
        return None


def _temp_c(text: str) -> float | None:
    """``temp=55.0'C`` (also plain millidegrees or a bare number) to Celsius."""
    line = _first_line(text)
    if not line:
        return None
    found = _TEMP.search(line)
    if found is None:
        return None
    value = _number(found.group(1))
    if value is None:
        return None
    return value / 1000.0 if value > 1000 else value


def _throttled_hex(text: str) -> str | None:
    """Keep the firmware's hex word as ``0x...``; anything unreadable is None."""
    line = _first_line(text)
    if not line:
        return None
    tail = line.split("=", 1)[1] if "=" in line else line
    found = _HEX.search(tail)
    if found is None:
        return None
    return f"0x{int(found.group(1), 16):05x}"


def _fan_rpm(text: str) -> int | None:
    """A sysfs fan line (``fan_rpm=4200`` or a bare fan1_input number)
    to whole revolutions per minute."""
    line = _first_line(text)
    if not line:
        return None
    tail = line.split("=", 1)[1] if "=" in line else line
    found = _TEMP.search(tail)
    if found is None:
        return None
    value = _number(found.group(1))
    return None if value is None else int(round(value))


def _uptime_s(text: str) -> float | None:
    """Uptime in seconds, whether ``up`` printed words or ``/proc/uptime`` printed a number."""
    line = _first_line(text)
    if not line:
        return None
    lowered = line.lower()
    total = 0.0
    matched = False
    for word, seconds in _UPTIME_WORDS:
        found = re.search(rf"(\d+(?:\.\d+)?)\s*{word}\b", lowered)
        if found is None:
            continue
        value = _number(found.group(1))
        if value is None:
            continue
        matched = True
        total += value * seconds
    if matched:
        return total
    first = lowered.split()[0].rstrip(",")
    value = _number(first)
    return value


def _wifi(text: str) -> tuple[str | None, int | None]:
    """The active ``nmcli -t`` row as ``(ssid, dBm)``, with dBm = signal percent / 2 - 100."""
    for line in text.splitlines():
        fields = [field.strip() for field in line.strip().strip('"').split(":")]
        if len(fields) < 3 or fields[0].lower() not in {"yes", "true", "1"}:
            continue
        ssid = _unescape_nmcli(fields[1])
        signal = _number(fields[2])
        if not ssid or signal is None:
            continue
        return ssid, int(round(signal / 2 - 100))
    return None, None


_NMCLI_ESCAPES = {"\\": "\\", ":": ":", "n": "\n", "t": "\t"}


def _unescape_nmcli(field: str) -> str:
    out: list[str] = []
    index = 0
    while index < len(field):
        character = field[index]
        if character == "\\" and index + 1 < len(field):
            nxt = field[index + 1]
            out.append(_NMCLI_ESCAPES.get(nxt, nxt))
            index += 2
            continue
        out.append(character)
        index += 1
    return "".join(out)


def _json_object(text: str) -> dict[str, Any]:
    line = _first_line(text)
    if not line:
        return {}
    try:
        decoded = json.loads(line)
    except ValueError:
        return {}
    return decoded if isinstance(decoded, dict) else {}


def _awake(state: dict[str, Any]) -> bool | None:
    """Whether the robot is awake, read from whatever state key the daemon sent."""
    candidates = [state.get("state"), state.get("robot_state"), state.get("power_state")]
    backend = state.get("backend_status")
    if isinstance(backend, dict):
        candidates.append(backend.get("motor_control_mode"))
    for candidate in candidates:
        if candidate is None:
            continue
        text = str(candidate).strip().lower()
        if not text:
            continue
        if text in _AWAKE_STATES:
            return True
        if text in _ASLEEP_STATES:
            return False
    return None


_AWAKE_STATES = {
    "running",
    "ready",
    "enabled",
    "gravity_compensation",
    "position",
    "awake",
    "on",
}
_ASLEEP_STATES = {
    "error",
    "stopped",
    "stopping",
    "not_initialized",
    "starting",
    "sleeping",
    "off",
}


def _power_facts(
    power_supply_text: str, state: dict[str, Any]
) -> tuple[float | None, bool | None]:
    """Battery percent and charger presence: the kernel supply first, then the daemon's report."""
    battery_pct: float | None = None
    charger_present: bool | None = None
    for line in power_supply_text.splitlines():
        value = _number(line.strip())
        if value is not None:
            battery_pct = value
            break
    power = state.get("power")
    facts: dict[str, Any] = power if isinstance(power, dict) else {}
    if battery_pct is None:
        for key in ("battery_percent", "battery_pct", "capacity", "soc"):
            value = _number(str(facts[key])) if facts.get(key) is not None else None
            if value is not None:
                battery_pct = value
                break
    if charger_present is None:
        for key in ("charger_present", "charging", "online"):
            raw = facts.get(key)
            if raw is None:
                continue
            text = str(raw).strip().lower()
            if text in {"true", "1", "yes", "on"}:
                charger_present = True
            elif text in {"false", "0", "no", "off"}:
                charger_present = False
            if charger_present is not None:
                break
    return battery_pct, charger_present