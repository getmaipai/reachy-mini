"""Reading the robot's raw command text into a VitalsSample, as pure functions."""

from __future__ import annotations

import json

from maipai_body.bodies.reachy_mini.vitals import VitalsSample
from maipai_body.bodies.reachy_mini.vitals_reader import (
    BLOCK_KEYS,
    SAMPLE_COMMAND,
    parse_sample,
    split_blocks,
)


def test_normal_readings_fill_every_field():
    outputs = {
        "vcgencmd_temp": "temp=55.0'C\n",
        "throttled": "throttled=0x50005\n",
        "fan": "fan_rpm=4200\n",
        "uptime": "up 5 hours, 57 minutes\n",
        "nmcli": "yes:sage-ap:62:aa:bb:cc:dd:ee:ff\nno:other-ap:31:11:22:33:44:55:66\n",
        "daemon_state": json.dumps(
            {
                "state": "running",
                "power": {"battery_percent": 88, "charger_present": False},
            }
        ),
        "power_supply": "87\n",
    }
    sample = parse_sample(at=120.5, reachable=True, outputs=outputs)
    assert sample == VitalsSample(
        at=120.5,
        reachable=True,
        awake=True,
        cpu_temp_c=55.0,
        throttled_hex="0x50005",
        fan_rpm=4200,
        wifi_rssi_dbm=-69,
        wifi_ap="sage-ap",
        uptime_s=21420.0,
        battery_pct=87.0,
        charger_present=False,
    )


def test_empty_outputs_give_none_never_zero():
    sample = parse_sample(at=0.0, reachable=True, outputs={})
    assert sample == VitalsSample(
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


def test_unreachable_keeps_the_reading_it_has():
    sample = parse_sample(at=9.0, reachable=False, outputs={"vcgencmd_temp": "temp=61.5'C"})
    assert (sample.reachable, sample.cpu_temp_c, sample.fan_rpm) == (False, 61.5, None)


def test_garbled_text_is_none_for_that_field_only():
    outputs = {
        "vcgencmd_temp": "temp=abc'C",
        "throttled": "\x00\x01 ??",
        "fan": "????",
        "uptime": "",
        "nmcli": "\x00\x01 garbage",
        "daemon_state": "{not json",
        "power_supply": "eighty percent",
    }
    sample = parse_sample(at=1.0, reachable=True, outputs=outputs)
    assert sample.cpu_temp_c is None
    assert sample.throttled_hex is None
    assert sample.fan_rpm is None
    assert sample.uptime_s is None
    assert (sample.wifi_rssi_dbm, sample.wifi_ap) == (None, None)
    assert (sample.battery_pct, sample.charger_present) == (None, None)


def test_throttle_hex_keeps_its_shape_and_reports_a_plain_number():
    outputs = {"throttled": "throttled=0x0"}
    assert parse_sample(at=1.0, reachable=True, outputs=outputs).throttled_hex == "0x00000"
    outputs = {"throttled": "throttled=0005"}
    assert parse_sample(at=1.0, reachable=True, outputs=outputs).throttled_hex == "0x00005"


def test_uptime_in_words_adds_days_hours_and_minutes():
    outputs = {"uptime": "up 3 days, 4 hours, 5 minutes"}
    assert parse_sample(at=1.0, reachable=True, outputs=outputs).uptime_s == (
        3 * 86400 + 4 * 3600 + 5 * 60
    )
    outputs = {"uptime": "up 42 minutes"}
    assert parse_sample(at=1.0, reachable=True, outputs=outputs).uptime_s == 42 * 60


def test_uptime_from_proc_has_fractional_seconds():
    outputs = {"uptime": "12345.67 45678.90"}
    assert parse_sample(at=1.0, reachable=True, outputs=outputs).uptime_s == 12345.67


def test_no_wifi_row_leaves_the_signal_unknown():
    outputs = {"nmcli": "no:sage-ap:62:aa:bb:cc:dd:ee:ff\nno:guest:12:11:22:33:44:55\n"}
    sample = parse_sample(at=1.0, reachable=True, outputs=outputs)
    assert (sample.wifi_rssi_dbm, sample.wifi_ap) == (None, None)


def test_unicode_ssid_survives_nmcli_quoting():
    outputs = {"nmcli": 'yes:\\\\u5c71\\\\u53e3-ap:70:aa:bb:cc:dd:ee:ff\n'}
    assert parse_sample(at=1.0, reachable=True, outputs=outputs).wifi_ap == "\\u5c71\\u53e3-ap"
    outputs = {"nmcli": "yes:Märten-5G:100:aa:bb:cc:dd:ee:ff\n"}
    sample = parse_sample(at=1.0, reachable=True, outputs=outputs)
    assert (sample.wifi_ap, sample.wifi_rssi_dbm) == ("Märten-5G", -50)


def test_battery_falls_back_to_the_daemon_when_power_supply_is_empty():
    outputs = {
        "power_supply": "",
        "daemon_state": json.dumps({"power": {"battery_percent": 64, "charger_present": True}}),
    }
    sample = parse_sample(at=1.0, reachable=True, outputs=outputs)
    assert (sample.battery_pct, sample.charger_present) == (64.0, True)


def test_extra_blank_lines_between_blocks_are_ignored():
    text = "\n\n== vcgencmd_temp\n\n\ntemp=48.2'C\n\n== fan\n\nfan_rpm=0\n\n"
    blocks = split_blocks(text)
    assert list(blocks) == ["", "vcgencmd_temp", "fan"]
    assert blocks[""] == ""
    sample = parse_sample(at=2.0, reachable=True, outputs=blocks)
    assert (sample.cpu_temp_c, sample.fan_rpm) == (48.2, 0)


def test_split_blocks_keeps_text_before_the_first_marker_under_an_empty_key():
    assert split_blocks("temp=55.0'C") == {"": "temp=55.0'C"}
    assert split_blocks("banner\n== fan\n4200\n") == {"": "banner", "fan": "4200"}
    assert split_blocks("") == {}


def test_sample_command_prints_every_key_once_and_reads_back():
    for key in BLOCK_KEYS:
        assert f'printf "== {key}\\n"' in SAMPLE_COMMAND
    assert SAMPLE_COMMAND.count("; ") >= len(BLOCK_KEYS) - 1
    assert "\n" not in SAMPLE_COMMAND and "'" not in SAMPLE_COMMAND
    collected = "\n".join(f"== {key}\nvalue-for-{key}" for key in BLOCK_KEYS)
    blocks = split_blocks(collected)
    assert blocks.pop("") == ""
    assert blocks == {key: f"value-for-{key}" for key in BLOCK_KEYS}


def test_round_trip_through_the_collected_text_matches_direct_parsing():
    outputs = {
        "vcgencmd_temp": "temp=52.0'C",
        "throttled": "throttled=0x0",
        "fan": "4200",
        "uptime": "up 1 hour",
        "nmcli": "yes:nova-net:55:aa:bb:cc:dd:ee:ff",
        "daemon_state": '{"state":"running"}',
        "power_supply": "91\n",
    }
    collected = "\n".join(f"== {key}\n{value}" for key, value in outputs.items())
    assert parse_sample(at=7.0, reachable=True, outputs=split_blocks(collected)) == parse_sample(
        at=7.0, reachable=True, outputs=outputs
    )


def test_awake_comes_from_the_daemon_state_and_stays_unknown_without_it():
    running = parse_sample(at=1.0, reachable=True, outputs={"daemon_state": '{"state":"running"}'})
    errored = parse_sample(at=1.0, reachable=True, outputs={"daemon_state": '{"state":"error"}'})
    bare = parse_sample(at=1.0, reachable=True, outputs={"daemon_state": "{}"})
    assert (running.awake, errored.awake, bare.awake) == (True, False, None)


def test_missing_keys_in_daemon_state_are_tolerated():
    outputs = {"daemon_state": json.dumps({"backend_status": {"ready": True}})}
    sample = parse_sample(at=1.0, reachable=True, outputs=outputs)
    assert (sample.awake, sample.battery_pct, sample.charger_present) == (None, None, None)