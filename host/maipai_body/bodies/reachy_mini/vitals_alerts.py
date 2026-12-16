"""Hardware health alerts derived from vitals samples."""

from __future__ import annotations

from dataclasses import dataclass

from maipai_body.bodies.reachy_mini.vitals import VitalsSample

OFFLINE_SECONDS = 120.0
GOOD_SAMPLES_TO_CLEAR = 2


@dataclass(frozen=True)
class Alert:
    code: str
    severity: str  # 'warn' or 'critical'
    message: str
    since: float


def evaluate(samples: list[VitalsSample], now: float) -> list[Alert]:
    """Return the active hardware health alerts for the given sample history."""
    state: dict[str, dict] = {}
    for index, sample in enumerate(samples):
        prev = samples[index - 1] if index > 0 else None
        _check_battery(state, sample)
        _check_temperature(state, sample, prev)
        _check_throttled(state, sample)
        _check_wifi(state, sample)
        _check_fan(state, sample)
    alerts = [
        Alert(
            code=code,
            severity=info["severity"],
            message=info["message"],
            since=info["since"],
        )
        for code, info in state.items()
        if info["active"]
    ]
    offline = _offline_alert(samples, now)
    if offline is not None:
        alerts.append(offline)
    return alerts


def _track(state: dict[str, dict], code: str, condition: bool, sample: VitalsSample,
           since: float | None, severity: str, message: str) -> None:
    info = state.get(code)
    if condition:
        if info is None or not info["active"]:
            state[code] = {
                "active": True,
                "since": since if since is not None else sample.at,
                "severity": severity,
                "message": message,
                "good": 0,
            }
        else:
            info.update(severity=severity, message=message, good=0)
    elif info is not None and info["active"]:
        info["good"] += 1
        if info["good"] >= GOOD_SAMPLES_TO_CLEAR:
            info["active"] = False


def _check_battery(state: dict[str, dict], sample: VitalsSample) -> None:
    pct = sample.battery_pct
    charging = sample.charger_present is True
    if pct is None:
        _track(state, "battery_low", False, sample, None, "warn", "")
        return
    low = pct <= 20 and not charging
    if low:
        if pct <= 10:
            _track(state, "battery_low", True, sample, sample.at, "critical",
                   f"Battery is at {pct:g}% which is critically low."
                   " Connect the charger now.")
        else:
            _track(state, "battery_low", True, sample, sample.at, "warn",
                   f"Battery is at {pct:g}%. Connect the charger soon"
                   " so the robot does not shut down.")
    else:
        _track(state, "battery_low", False, sample, None, "warn", "")


def _check_temperature(state: dict[str, dict], sample: VitalsSample,
                       prev: VitalsSample | None) -> None:
    temp = sample.cpu_temp_c
    prev_temp = prev.cpu_temp_c if prev is not None else None
    hot_now = temp is not None and temp >= 75
    hot_prev = prev_temp is not None and prev_temp >= 75
    hot = hot_now and hot_prev
    if hot and temp is not None:
        if temp >= 80:
            _track(state, "temperature", True, sample, prev.at if prev is not None else sample.at,
                   "critical",
                   f"CPU temperature reached {temp:g} C. Stop heavy work,"
                   " let the robot cool and check airflow.")
        else:
            _track(state, "temperature", True, sample, prev.at if prev is not None else sample.at,
                   "warn",
                   f"CPU temperature reached {temp:g} C. Check airflow and reduce load"
                   " before it climbs further.")
    else:
        _track(state, "temperature", False, sample, None, "warn", "")


def _check_throttled(state: dict[str, dict], sample: VitalsSample) -> None:
    flags = _hex_value(sample.throttled_hex)
    if flags != 0:
        _track(state, "throttled", True, sample, sample.at, "warn",
               "The robot reports an under-voltage or throttle flag. Check the"
               " power supply and cooling so it can run at full speed.")
    else:
        _track(state, "throttled", False, sample, None, "warn", "")


def _check_wifi(state: dict[str, dict], sample: VitalsSample) -> None:
    rssi = sample.wifi_rssi_dbm
    if rssi is not None and rssi <= -75:
        _track(state, "wifi_weak", True, sample, sample.at, "warn",
               f"Wi-Fi signal is weak at {rssi} dBm."
               " Move the robot closer to the access point.")
    else:
        _track(state, "wifi_weak", False, sample, None, "warn", "")


def _check_fan(state: dict[str, dict], sample: VitalsSample) -> None:
    temp = sample.cpu_temp_c
    stopped = sample.fan_rpm == 0 and temp is not None and temp >= 70
    if stopped and temp is not None:
        _track(state, "fan_stopped", True, sample, sample.at, "critical",
               f"The fan has stopped while the CPU is at {temp:g} C."
               " Check the fan connection and let the robot cool.")
    else:
        _track(state, "fan_stopped", False, sample, None, "warn", "")


def _offline_alert(samples: list[VitalsSample], now: float) -> Alert | None:
    if not samples:
        return None
    last_seen = max((s.at for s in samples if s.reachable), default=samples[0].at)
    latest = samples[-1].at
    since = last_seen + OFFLINE_SECONDS
    if now - latest < OFFLINE_SECONDS or now < since:
        return None
    return Alert(
        code="offline",
        severity="critical",
        message=(
            "The robot has not answered for more than 120 seconds. "
            "Check its power and network connection."
        ),
        since=since,
    )


def _hex_value(value: str | None) -> int:
    if value is None:
        return 0
    try:
        return int(value, 16)
    except ValueError:
        return 0
