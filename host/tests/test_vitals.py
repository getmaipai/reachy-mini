from maipai_body.bodies.reachy_mini.vitals import (
    VitalsSample,
    VitalsWatcher,
    from_jsonl,
    to_jsonl,
)


def sample(at, **kwargs):
    fields = dict(
        reachable=True,
        awake=True,
        cpu_temp_c=50.0,
        throttled_hex="0x0",
        fan_rpm=1000,
        wifi_rssi_dbm=-50,
        wifi_ap="ap-a",
        uptime_s=100.0,
        battery_pct=None,
        charger_present=None,
    )
    fields.update(kwargs)
    return VitalsSample(at=at, **fields)


def kinds(events):
    return [event.kind for event in events]


def test_offline_requires_three_consecutive_polls():
    watcher = VitalsWatcher()
    watcher.feed(sample(0))
    assert watcher.feed(sample(1, reachable=False)) == []
    assert watcher.feed(sample(2, reachable=False)) == []
    events = watcher.feed(sample(3, reachable=False))
    assert kinds(events) == ["offline"]
    assert events[0].last_good == sample(0)


def test_flapping_does_not_repeat_offline_until_back():
    watcher = VitalsWatcher()
    watcher.feed(sample(1, reachable=False))
    watcher.feed(sample(2, reachable=False))
    assert kinds(watcher.feed(sample(3, reachable=False))) == ["offline"]
    assert watcher.feed(sample(4, reachable=False)) == []
    assert kinds(watcher.feed(sample(5))) == ["back"]
    assert watcher.feed(sample(6, reachable=False)) == []
    assert watcher.feed(sample(7, reachable=False)) == []
    assert kinds(watcher.feed(sample(8, reachable=False))) == ["offline"]


def test_offline_cause_ranks_battery_heat_wifi():
    watcher = VitalsWatcher()
    watcher.feed(sample(0, battery_pct=12, cpu_temp_c=84, wifi_rssi_dbm=-82))
    watcher.feed(sample(1, reachable=False))
    watcher.feed(sample(2, reachable=False))
    event = watcher.feed(sample(3, reachable=False))[0]
    assert event.probable_causes == ["battery_low", "overheating", "wifi_weak"]


def test_offline_cause_is_powered_off_unknown_without_evidence():
    watcher = VitalsWatcher()
    watcher.feed(sample(0))
    for t in (1, 2):
        watcher.feed(sample(t, reachable=False))
    event = watcher.feed(sample(3, reachable=False))[0]
    assert event.probable_causes == ["powered_off_unknown"]


def test_heat_crossings_hysteresis_and_rearming():
    watcher = VitalsWatcher()
    assert kinds(watcher.feed(sample(1, cpu_temp_c=75))) == ["heat_warn"]
    assert watcher.feed(sample(2, cpu_temp_c=76)) == []
    assert kinds(watcher.feed(sample(3, cpu_temp_c=82))) == ["heat_critical"]
    assert watcher.feed(sample(4, cpu_temp_c=78)) == []
    assert kinds(watcher.feed(sample(5, cpu_temp_c=76))) == ["heat_warn"]
    assert kinds(watcher.feed(sample(6, cpu_temp_c=71))) == []
    assert kinds(watcher.feed(sample(7, cpu_temp_c=82))) == ["heat_critical"]


def test_unknown_battery_never_alerts():
    watcher = VitalsWatcher()
    assert watcher.feed(sample(1, battery_pct=None)) == []


def test_battery_thresholds_only_once_per_crossing():
    watcher = VitalsWatcher()
    assert kinds(watcher.feed(sample(1, battery_pct=20))) == ["battery_low"]
    assert watcher.feed(sample(2, battery_pct=18)) == []
    assert kinds(watcher.feed(sample(3, battery_pct=10))) == ["battery_critical"]
    assert watcher.feed(sample(4, battery_pct=9)) == []


def test_back_reports_duration_and_uptime_reset():
    watcher = VitalsWatcher()
    watcher.feed(sample(10, uptime_s=500))
    for t in (12, 14, 16):
        events = watcher.feed(sample(t, reachable=False, uptime_s=501))
    assert kinds(events) == ["offline"]
    back = watcher.feed(sample(25, uptime_s=2))[0]
    assert back.offline_duration_s == 9
    assert back.rebooted is True


def test_throttled_fan_and_wifi_events():
    watcher = VitalsWatcher()
    assert kinds(watcher.feed(sample(1, throttled_hex="0x50000"))) == ["throttled"]
    assert kinds(watcher.feed(sample(2, cpu_temp_c=61, fan_rpm=0))) == ["fan_stopped"]
    assert watcher.feed(sample(3, wifi_rssi_dbm=-80)) == []
    assert watcher.feed(sample(4, wifi_rssi_dbm=-80)) == []
    assert kinds(watcher.feed(sample(5, wifi_rssi_dbm=-80))) == ["wifi_weak"]


def test_jsonl_round_trip_preserves_unknowns():
    original = sample(42.5, reachable=False, battery_pct=None, fan_rpm=None)
    assert from_jsonl(to_jsonl(original)) == original
