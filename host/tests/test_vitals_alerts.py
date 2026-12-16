"""Tests for hardware health alerts derived from vitals samples."""

from __future__ import annotations

from maipai_body.bodies.reachy_mini.vitals import VitalsSample
from maipai_body.bodies.reachy_mini.vitals_alerts import Alert, evaluate


def sample(at: float, **kw) -> VitalsSample:
    base = dict(
        at=at,
        reachable=True,
        awake=True,
        cpu_temp_c=None,
        throttled_hex="0",
        fan_rpm=3000,
        wifi_rssi_dbm=-50,
        wifi_ap="lab-ap",
        uptime_s=100.0,
        battery_pct=80.0,
        charger_present=False,
    )
    base.update(kw)
    return VitalsSample(**base)


def codes(alerts: list[Alert]) -> set[str]:
    return {a.code for a in alerts}


def test_battery_low_warn_at_20() -> None:
    alerts = evaluate([sample(0.0, battery_pct=20.0)], now=0.0)
    assert "battery_low" in codes(alerts)
    a = next(a for a in alerts if a.code == "battery_low")
    assert a.severity == "warn"
    assert "charger" in a.message.lower()


def test_battery_critical_at_10_and_not_when_charging() -> None:
    alerts = evaluate([sample(0.0, battery_pct=9.0)], now=0.0)
    a = next(a for a in alerts if a.code == "battery_low")
    assert a.severity == "critical"
    alerts = evaluate([sample(0.0, battery_pct=9.0, charger_present=True)], now=0.0)
    assert "battery_low" not in codes(alerts)


def test_battery_unknown_never_alerts() -> None:
    alerts = evaluate([sample(0.0, battery_pct=None)], now=0.0)
    assert "battery_low" not in codes(alerts)


def test_temperature_needs_two_samples_in_a_row() -> None:
    one = evaluate([sample(0.0, cpu_temp_c=76.0)], now=0.0)
    assert "temperature" not in codes(one)
    two = evaluate([sample(0.0, cpu_temp_c=76.0), sample(1.0, cpu_temp_c=77.0)], now=1.0)
    a = next(a for a in two if a.code == "temperature")
    assert a.severity == "warn"
    assert a.since == 0.0


def test_temperature_critical_at_80() -> None:
    alerts = evaluate(
        [sample(0.0, cpu_temp_c=81.0), sample(1.0, cpu_temp_c=82.0)], now=1.0
    )
    a = next(a for a in alerts if a.code == "temperature")
    assert a.severity == "critical"


def test_throttled_flags_report_under_voltage_or_throttle() -> None:
    alerts = evaluate([sample(0.0, throttled_hex="0x50000")], now=0.0)
    a = next(a for a in alerts if a.code == "throttled")
    assert a.severity == "warn"
    assert "power" in a.message.lower() or "cool" in a.message.lower()
    clean = evaluate([sample(0.0, throttled_hex="0")], now=0.0)
    assert "throttled" not in codes(clean)


def test_wifi_weak_at_minus_75() -> None:
    alerts = evaluate([sample(0.0, wifi_rssi_dbm=-75)], now=0.0)
    a = next(a for a in alerts if a.code == "wifi_weak")
    assert a.severity == "warn"
    strong = evaluate([sample(0.0, wifi_rssi_dbm=-74)], now=0.0)
    assert "wifi_weak" not in codes(strong)


def test_robot_offline_after_120_seconds_without_reachable_sample() -> None:
    s1 = sample(0.0)
    s2 = sample(10.0, reachable=False)
    alerts = evaluate([s1, s2], now=135.0)
    a = next(a for a in alerts if a.code == "offline")
    assert a.severity == "critical"
    assert a.since == 120.0
    recent = evaluate([s1, sample(100.0, reachable=False)], now=130.0)
    assert "offline" not in codes(recent)


def test_fan_stopped_while_hot() -> None:
    alerts = evaluate([sample(0.0, fan_rpm=0, cpu_temp_c=70.0)], now=0.0)
    a = next(a for a in alerts if a.code == "fan_stopped")
    assert a.severity == "critical"
    cool = evaluate([sample(0.0, fan_rpm=0, cpu_temp_c=69.0)], now=0.0)
    assert "fan_stopped" not in codes(cool)


def test_alert_clears_only_after_two_good_samples() -> None:
    hot1 = sample(0.0, cpu_temp_c=76.0)
    hot2 = sample(1.0, cpu_temp_c=77.0)
    ok1 = sample(2.0, cpu_temp_c=50.0)
    ok2 = sample(3.0, cpu_temp_c=50.0)
    still = evaluate([hot1, hot2, ok1], now=2.0)
    assert "temperature" in codes(still)
    cleared = evaluate([hot1, hot2, ok1, ok2], now=3.0)
    assert "temperature" not in codes(cleared)


def test_message_says_what_is_wrong_and_what_to_do() -> None:
    alerts = evaluate([sample(0.0, battery_pct=5.0)], now=0.0)
    a = next(a for a in alerts if a.code == "battery_low")
    assert len(a.message.split()) >= 5
    assert any(w in a.message.lower() for w in ("connect", "plug", "charge"))


def test_offline_uses_last_reachable_sample_even_when_later_samples_are_unreachable() -> None:
    good = sample(0.0)
    bad1 = sample(5.0, reachable=False)
    bad2 = sample(9.0, reachable=False)
    alerts = evaluate([good, bad1, bad2], now=130.0)
    a = next(a for a in alerts if a.code == "offline")
    assert a.since == 120.0
    still_up = evaluate([sample(0.0), sample(10.0)], now=110.0)
    assert "offline" not in codes(still_up)


def test_unknown_values_never_alert() -> None:
    unknown = VitalsSample(
        at=0.0,
        reachable=True,
        awake=None,
        cpu_temp_c=None,
        throttled_hex=None,
        fan_rpm=None,
        wifi_rssi_dbm=None,
        wifi_ap=None,
        uptime_s=None,
        battery_pct=None,
        charger_present=None,
    )
    alerts = evaluate([unknown], now=0.0)
    assert codes(alerts) == set()


def test_throttle_severity_follows_current_flag_and_message_mentions_under_voltage() -> None:
    flagged = evaluate([sample(0.0, throttled_hex="0x50000")], now=0.0)
    a = next(a for a in flagged if a.code == "throttled")
    assert "under-voltage" in a.message.lower()
    still_active = evaluate(
        [sample(0.0, throttled_hex="0x50000"), sample(1.0, throttled_hex="0")], now=1.0
    )
    assert "throttled" in codes(still_active)
    cleared = evaluate(
        [
            sample(0.0, throttled_hex="0x50000"),
            sample(1.0, throttled_hex="0"),
            sample(2.0, throttled_hex="0"),
        ],
        now=2.0,
    )
    assert "throttled" not in codes(cleared)


def test_temperature_clears_after_two_good_samples_but_not_one() -> None:
    hot1 = sample(0.0, cpu_temp_c=76.0)
    hot2 = sample(1.0, cpu_temp_c=77.0)
    ok1 = sample(2.0, cpu_temp_c=50.0)
    one_good = evaluate([hot1, hot2, ok1], now=2.0)
    assert "temperature" in codes(one_good)
    two_good = evaluate([hot1, hot2, ok1, sample(3.0, cpu_temp_c=50.0)], now=3.0)
    assert "temperature" not in codes(two_good)


def test_fan_stopped_clears_after_two_cool_samples() -> None:
    hot1 = sample(0.0, fan_rpm=0, cpu_temp_c=72.0)
    hot2 = sample(1.0, fan_rpm=0, cpu_temp_c=71.0)
    cool1 = sample(2.0, fan_rpm=3000, cpu_temp_c=40.0)
    active = evaluate([hot1, hot2, cool1], now=2.0)
    assert "fan_stopped" in codes(active)
    cleared = evaluate([hot1, hot2, cool1, sample(3.0, fan_rpm=3000, cpu_temp_c=39.0)], now=3.0)
    assert "fan_stopped" not in codes(cleared)


def test_wifi_weak_clears_after_two_strong_samples() -> None:
    weak1 = sample(0.0, wifi_rssi_dbm=-80)
    weak2 = sample(1.0, wifi_rssi_dbm=-79)
    strong1 = sample(2.0, wifi_rssi_dbm=-50)
    active = evaluate([weak1, weak2, strong1], now=2.0)
    assert "wifi_weak" in codes(active)
    cleared = evaluate([weak1, weak2, strong1, sample(3.0, wifi_rssi_dbm=-50)], now=3.0)
    assert "wifi_weak" not in codes(cleared)


def test_battery_recovers_to_warn_when_charge_drops_below_critical_then_rises() -> None:
    low = sample(0.0, battery_pct=5.0)
    mid = sample(1.0, battery_pct=15.0)
    alerts = evaluate([low, mid], now=1.0)
    a = next(a for a in alerts if a.code == "battery_low")
    assert a.severity == "warn"
    assert a.since == 0.0


def test_since_reflects_first_bad_sample() -> None:
    alerts = evaluate(
        [sample(0.0, wifi_rssi_dbm=-80), sample(5.0, wifi_rssi_dbm=-80)], now=5.0
    )
    a = next(a for a in alerts if a.code == "wifi_weak")
    assert a.since == 0.0
