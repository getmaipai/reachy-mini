"""Pure robot health observations and alert transitions."""

from __future__ import annotations

import json
from collections import deque
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class VitalsSample:
    at: float
    reachable: bool
    awake: bool | None = None
    cpu_temp_c: float | None = None
    throttled_hex: str | None = None
    fan_rpm: int | None = None
    wifi_rssi_dbm: int | None = None
    wifi_ap: str | None = None
    uptime_s: float | None = None
    battery_pct: float | None = None
    charger_present: bool | None = None


@dataclass(frozen=True)
class VitalsEvent:
    kind: str
    severity: str
    text: str
    last_good: VitalsSample | None = None
    probable_causes: list[str] | None = None
    offline_duration_s: float | None = None
    rebooted: bool | None = None


def to_jsonl(sample: VitalsSample) -> str:
    """Serialize a single sample as one JSONL record."""
    return json.dumps(asdict(sample), separators=(",", ":"), sort_keys=True)


def from_jsonl(line: str) -> VitalsSample:
    """Parse one JSONL record."""
    return VitalsSample(**json.loads(line))


class VitalsWatcher:
    """Turn caller-supplied samples into transition alerts without doing I/O."""

    def __init__(self) -> None:
        self.samples: deque[VitalsSample] = deque(maxlen=120)
        self.last_seen_reachable: float | None = None
        self._last_good: VitalsSample | None = None
        self._unreachable_count = 0
        self._offline = False
        self._offline_started: float | None = None
        self._pre_offline_uptime: float | None = None
        self._heat_warn_active = False
        self._heat_critical_active = False
        self._battery_low_active = False
        self._battery_critical_active = False
        self._throttled_active = False
        self._fan_stopped_active = False
        self._wifi_weak_count = 0
        self._wifi_weak_active = False

    def feed(self, sample: VitalsSample) -> list[VitalsEvent]:
        self.samples.append(sample)
        events: list[VitalsEvent] = []
        if sample.reachable:
            self.last_seen_reachable = sample.at
            self._unreachable_count = 0
            if self._offline:
                duration = max(0.0, sample.at - (self._offline_started or sample.at))
                rebooted = (
                    self._pre_offline_uptime is not None
                    and sample.uptime_s is not None
                    and sample.uptime_s < self._pre_offline_uptime
                )
                hint = " The uptime reset, so the robot rebooted." if rebooted else ""
                events.append(VitalsEvent(
                    "back", "info",
                    f"The robot is reachable again after {duration:g} seconds offline.{hint}",
                    offline_duration_s=duration, rebooted=rebooted,
                ))
                self._offline = False
                self._offline_started = None
            self._last_good = sample
            self._add_reading_events(sample, events)
        else:
            self._unreachable_count += 1
            if self._unreachable_count >= 3 and not self._offline:
                self._offline = True
                self._offline_started = sample.at
                self._pre_offline_uptime = self._last_good.uptime_s if self._last_good else None
                causes = self._probable_causes()
                last = self._last_good
                details = self._last_reading_text(last)
                cause = causes[0]
                advice = {
                    "battery_low": "Check the battery charge and connect the charger.",
                    "overheating": "Let the robot cool and check its vents and fan.",
                    "wifi_weak": "Move it closer to the access point.",
                    "powered_off_unknown": "Check the robot's power and network connection.",
                }[cause]
                clock = self._clock_text(sample.at)
                cause_text = self._cause_text(cause)
                events.append(VitalsEvent(
                    "offline", "critical",
                    (
                        f"The robot went offline at {clock}."
                        f" Its last reading: {details}"
                        f" Likely cause: {cause_text}. {advice}"
                    ),
                    last_good=last, probable_causes=causes,
                ))
        return events

    def _add_reading_events(self, sample: VitalsSample, events: list[VitalsEvent]) -> None:
        temp = sample.cpu_temp_c
        if temp is not None:
            if temp >= 82 and not self._heat_critical_active:
                events.append(self._event(
                    "heat_critical", "critical",
                    "CPU temperature reached 82 C. Let the robot cool and check airflow.",
                ))
                self._heat_critical_active = True
                self._heat_warn_active = True
            elif self._heat_critical_active and temp <= 77:
                self._heat_critical_active = False
                self._heat_warn_active = False
            if self._heat_warn_active and temp <= 70:
                self._heat_warn_active = False
            if temp >= 75 and not self._heat_warn_active and not self._heat_critical_active:
                events.append(self._event(
                    "heat_warn", "warning",
                    "CPU temperature reached 75 C. Check airflow and reduce load.",
                ))
                self._heat_warn_active = True
        throttled = sample.throttled_hex is not None and _hex_value(sample.throttled_hex) != 0
        if throttled and not self._throttled_active:
            events.append(self._event(
                "throttled", "warning",
                "The robot reports throttling. Check power, cooling, and the throttling flags.",
            ))
        self._throttled_active = throttled
        fan_stopped = sample.fan_rpm == 0 and temp is not None and temp > 60
        if fan_stopped and not self._fan_stopped_active:
            events.append(self._event(
                "fan_stopped", "critical",
                "The fan stopped while the CPU is over 60 C. Check the fan and cool the robot.",
            ))
        self._fan_stopped_active = fan_stopped
        pct = sample.battery_pct
        if pct is not None:
            if pct <= 10 and not self._battery_critical_active:
                events.append(self._event(
                    "battery_critical", "critical",
                    "Battery is at 10% or lower. Connect the charger now.",
                ))
                self._battery_critical_active = True
                self._battery_low_active = True
            elif pct <= 20 and not self._battery_low_active:
                events.append(self._event(
                    "battery_low", "warning",
                    "Battery is at 20% or lower. Connect the charger soon.",
                ))
                self._battery_low_active = True
            elif pct > 20:
                self._battery_low_active = False
                self._battery_critical_active = False
        if sample.wifi_rssi_dbm is not None and sample.wifi_rssi_dbm < -75:
            self._wifi_weak_count += 1
            if self._wifi_weak_count >= 3 and not self._wifi_weak_active:
                events.append(self._event(
                    "wifi_weak", "warning",
                    "Wi-Fi signal is weaker than -75 dBm for 3 polls."
                    " Move the robot closer to the access point.",
                ))
                self._wifi_weak_active = True
        else:
            self._wifi_weak_count = 0
            self._wifi_weak_active = False

    def _probable_causes(self) -> list[str]:
        last = self._last_good
        if last is None:
            return ["powered_off_unknown"]
        causes: list[str] = []
        battery_trend = [
            s.battery_pct
            for s in list(self.samples)[-4:]
            if s.reachable and s.battery_pct is not None
        ]
        fast_fall = len(battery_trend) >= 2 and battery_trend[-1] - battery_trend[0] <= -10
        if (last.battery_pct is not None and last.battery_pct < 15) or fast_fall:
            causes.append("battery_low")
        if (last.cpu_temp_c is not None and last.cpu_temp_c > 80) or (
            last.throttled_hex is not None and _hex_value(last.throttled_hex) != 0
        ):
            causes.append("overheating")
        recent = list(self.samples)[-3:]
        ap_changed = len({s.wifi_ap for s in recent if s.reachable and s.wifi_ap is not None}) > 1
        if (last.wifi_rssi_dbm is not None and last.wifi_rssi_dbm < -75) or ap_changed:
            causes.append("wifi_weak")
        return causes or ["powered_off_unknown"]

    @staticmethod
    def _event(kind: str, severity: str, text: str) -> VitalsEvent:
        return VitalsEvent(kind, severity, text)

    @staticmethod
    def _clock_text(at: float) -> str:
        minutes = int(at // 60) % (24 * 60)
        return f"{minutes // 60:02d}:{minutes % 60:02d}"

    @staticmethod
    def _cause_text(cause: str) -> str:
        return {
            "battery_low": "low battery",
            "overheating": "overheating",
            "wifi_weak": "weak Wi-Fi",
            "powered_off_unknown": "unknown power loss",
        }[cause]

    @staticmethod
    def _last_reading_text(sample: VitalsSample | None) -> str:
        if sample is None:
            return "no readings available."
        readings = []
        if sample.cpu_temp_c is not None:
            readings.append(f"{sample.cpu_temp_c:g} C")
        if sample.wifi_rssi_dbm is not None:
            readings.append(f"Wi-Fi {sample.wifi_rssi_dbm} dBm")
        return (", ".join(readings) if readings else "no readings available") + "."


def _hex_value(value: str) -> int:
    try:
        return int(value, 16)
    except ValueError:
        return 0
