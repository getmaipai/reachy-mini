"""The state frame the robot sends Home: only what it can measure, in the shape of the shared RobotState record."""
import io
import json
import urllib.error

import home_report

NOW = 1_800_000_000.0


def reading(volts, state="battery", at=NOW - 5):
    return {"volts": volts, "state": state, "at": at}


def test_power_on_battery_has_a_guessed_time_left():
    p = home_report.power_record(reading(6.2), NOW)
    assert p["state"] == "battery" and p["volts"] == 6.2
    assert p["warn_volts"] == 6.1 and p["urgent_volts"] == 6.0
    assert p["minutes_left"] == 30 and p["minutes_left_is_floor"] is False and p["estimated"] is True
    assert p["updated_at"].endswith("Z")
    assert "battery_level" not in p            # nothing measures it


def test_time_left_follows_the_one_discharge_run():
    left = {v: home_report.power_record(reading(v), NOW)["minutes_left"] for v in (6.6, 6.4, 6.3, 6.25, 6.2, 6.1, 6.0, 5.8)}
    assert left == {6.6: 60, 6.4: 60, 6.3: 50, 6.25: 40, 6.2: 30, 6.1: 12, 6.0: 7, 5.8: 7}
    assert home_report.power_record(reading(6.5), NOW)["minutes_left_is_floor"] is True


def test_plugged_has_no_time_left_and_a_stale_or_missing_reading_has_no_power():
    plugged = home_report.power_record(reading(7.3, "plugged"), NOW)
    assert "minutes_left" not in plugged and "estimated" not in plugged
    assert home_report.power_record(reading(6.2, at=NOW - 120), NOW) is None
    assert home_report.power_record(None, NOW) is None


def test_activity_follows_what_the_robot_is_doing():
    act = home_report.activity
    assert act(asleep=None, reconnecting=False, talking=False, voice=None) == "starting"
    assert act(asleep=True, reconnecting=False, talking=False, voice=None) == "sleeping"
    assert act(asleep=False, reconnecting=True, talking=False, voice=None) == "reconnecting"
    assert act(asleep=False, reconnecting=False, talking=True, voice="thinking") == "thinking"
    assert act(asleep=False, reconnecting=False, talking=True, voice=None) == "listening"
    assert act(asleep=False, reconnecting=False, talking=False, voice="speaking") == "idle"


def test_health_reports_only_what_was_measured():
    h = home_report.health_record(home_report.power_record(reading(6.0, "low"), NOW), {"cpu_temp": 81.0, "disk": 50.0},
                                  motors=[], now=NOW)
    assert h["state"] == "failed"              # 6.0 volts needs power now
    assert h["temperatures"] == [{"name": "processor", "celsius": 81.0, "state": "warn"}]
    assert h["disk_percent"] == 50.0 and "cpu_percent" not in h and "memory_percent" not in h and "fan" not in h
    names = {c["name"]: c for c in h["checks"]}
    assert names["power"]["state"] == "failed" and names["power"]["advice"]
    assert names["motors"]["state"] == "ok" and "memory" not in names


def test_a_stuck_motor_and_no_power_reading():
    h = home_report.health_record(None, {}, motors=["right_antenna"], now=NOW)
    assert h["power"] == {"state": "unknown"} and h["temperatures"] == []
    assert h["state"] == "failed" and "right antenna" in [c for c in h["checks"] if c["name"] == "motors"][0]["message"]


def test_the_frame_derives_on_battery():
    f = home_report.frame("idle", talking=False, power=home_report.power_record(reading(6.5), NOW), health=None)
    assert f["activity"] == "idle" and f["muted"] is False and f["tracking"] is False and f["on_battery"] is True
    bare = home_report.frame("sleeping", talking=False, power=None, health=None)
    assert "power" not in bare and "on_battery" not in bare


def test_an_older_hub_still_gets_the_activity():
    sent = []

    def put(body):
        sent.append(json.loads(body))
        if "power" in sent[-1]:
            raise urllib.error.HTTPError("u", 400, "bad", {}, io.BytesIO())

    home_report.send({"activity": "idle", "muted": False, "tracking": False, "power": {"state": "battery"}}, put)
    assert len(sent) == 2 and "power" not in sent[1] and sent[1]["activity"] == "idle"


def test_the_reporter_beats_faster_than_every_15_seconds():
    assert home_report.EVERY_S <= 15
