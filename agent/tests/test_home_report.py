"""What this robot sends Home: the numbers are this robot's own, the record and the frame are commons (tested there)."""
import home_report

NOW = 1_800_000_000.0


def reading(volts, state="battery", at=NOW - 5):
    return {"volts": volts, "state": state, "at": at}


def test_power_on_battery_has_a_guessed_time_left_and_no_percentage():
    p = home_report.power_record(reading(6.2), NOW)
    assert p["state"] == "battery" and p["volts"] == 6.2 and p["warn_volts"] == 6.1 and p["urgent_volts"] == 6.0
    assert p["minutes_left"] == 30 and p["estimated"] is True and "battery_level" not in p


def test_time_left_follows_the_one_discharge_run():
    left = {v: home_report.power_record(reading(v), NOW)["minutes_left"] for v in (6.6, 6.4, 6.3, 6.25, 6.2, 6.1, 6.0, 5.8)}
    assert left == {6.6: 60, 6.4: 60, 6.3: 50, 6.25: 40, 6.2: 30, 6.1: 12, 6.0: 7, 5.8: 7}
    assert home_report.power_record(reading(6.5), NOW)["minutes_left_is_floor"] is True


def test_a_stale_missing_or_broken_reading_has_no_power():
    assert "minutes_left" not in home_report.power_record(reading(7.3, "plugged"), NOW)
    assert home_report.power_record(reading(6.2, at=NOW - 120), NOW) is None
    assert home_report.power_record(None, NOW) is None
    assert home_report.power_record({"state": "battery"}, NOW) is None


def test_health_uses_this_robots_limits():
    h = home_report.health_record(home_report.power_record(reading(6.0, "low"), NOW), {"cpu_temp": 81.0, "disk": 50.0}, [], NOW)
    assert h["state"] == "failed" and h["temperatures"] == [{"name": "processor", "celsius": 81.0, "state": "warn"}]
    assert h["disk_percent"] == 50.0 and "fan" not in h
    stuck = home_report.health_record(None, {}, ["right_antenna"], NOW)
    assert stuck["state"] == "failed" and stuck["power"] == {"state": "unknown"}


def test_the_frame_follows_what_the_robot_is_doing():
    power = home_report.power_record(reading(6.5), NOW)
    f = home_report.frame(False, False, False, None, power, None)
    assert f["activity"] == "idle" and f["muted"] is False and f["tracking"] is False and f["on_battery"] is True
    assert "health" not in f and "battery_level" not in f
    assert home_report.frame(None, False, False, None, None, None)["activity"] == "starting"
    assert home_report.frame(True, False, False, None, None, None)["activity"] == "sleeping"
    assert home_report.frame(False, True, False, None, None, None)["activity"] == "reconnecting"
    assert home_report.frame(False, False, True, "thinking", None, None)["activity"] == "thinking"
    assert home_report.frame(False, False, True, None, None, None)["activity"] == "listening"
    bare = home_report.frame(True, False, False, None, None, None)
    assert set(bare) == {"activity", "muted", "tracking"}


def test_the_reporter_beats_faster_than_every_15_seconds():
    assert home_report.EVERY_S <= 15


def test_the_agent_version_is_the_deployed_commit_or_nothing(tmp_path, monkeypatch):
    stamp = tmp_path / "DEPLOYED"
    stamp.write_text("commit=abc1234 dirty=0 at=2026-12-25T07:00Z manifest=ff\n")
    assert home_report.agent_version(str(stamp)) == "abc1234"
    stamp.write_text("commit=abc1234 dirty=1 at=x\n")
    assert home_report.agent_version(str(stamp)) == "abc1234-dirty"
    stamp.write_text("commit=unknown dirty=0\n")
    assert home_report.agent_version(str(stamp)) is None
    assert home_report.agent_version(str(tmp_path / "missing")) is None


def test_the_frame_sends_the_versions_it_knows_and_nothing_else(tmp_path, monkeypatch):
    stamp = tmp_path / "DEPLOYED"
    stamp.write_text("commit=abc1234 dirty=0\n")
    monkeypatch.setattr(home_report, "DEPLOYED", str(stamp))
    body = home_report.frame(False, False, False, None, None, None, daemon_version="1.16.0")
    assert body["app_version"] == "abc1234" and body["daemon_version"] == "1.16.0"
    monkeypatch.setattr(home_report, "DEPLOYED", str(tmp_path / "missing"))
    body = home_report.frame(False, False, False, None, None, None)
    assert "app_version" not in body and "daemon_version" not in body
