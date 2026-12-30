"""What this robot sends Home: the numbers are this robot's own, the record and the frame are commons (tested there)."""
import home_report

NOW = 1_800_000_000.0


def reading(volts, state="battery", at=NOW - 5):
    return {"volts": volts, "state": state, "at": at}


def test_power_on_battery_has_a_guessed_time_left_and_no_percentage():
    p = home_report.power_record(reading(6.2), NOW)
    assert p["state"] == "battery" and p["volts"] == 6.2 and p["warn_volts"] == 6.3 and p["urgent_volts"] == 6.0
    assert p["minutes_left"] == 30 and p["estimated"] is True and "battery_level" not in p


def test_time_left_follows_the_one_discharge_run():
    left = {v: home_report.power_record(reading(v), NOW)["minutes_left"] for v in (6.6, 6.4, 6.3, 6.25, 6.2, 6.1, 6.0, 5.8)}
    assert left == {6.6: 60, 6.4: 60, 6.3: 50, 6.25: 40, 6.2: 30, 6.1: 12, 6.0: 7, 5.8: 7}
    assert home_report.power_record(reading(6.5), NOW)["minutes_left_is_floor"] is True


def test_plan_ah6_warn_volts_not_below_governor_low():
    """The Home warning has to fire before the governor halves the speed, so warn volts sit at or above the governor's low mark."""
    import governed_daemon as gd
    assert home_report.WARN_VOLTS >= gd.LOW_V
    assert home_report.power_record(reading(gd.LOW_V), NOW)["warn_volts"] == home_report.WARN_VOLTS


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


def test_declared_capabilities_come_from_the_kit_list_and_add_the_face_only_when_the_eyes_board_answers(tmp_path):
    listed = tmp_path / "capabilities.txt"
    listed.write_text("# what this robot has\ncamera\n\nmotion  # head and body\npower\n")
    assert home_report.declared_capabilities(False, str(listed)) == ["camera", "motion", "power"]
    assert home_report.declared_capabilities(True, str(listed)) == ["camera", "face_display", "motion", "power"]
    assert home_report.declared_capabilities(True, str(tmp_path / "missing.txt")) is None     # unknown is sent as unknown, never as none


def test_the_kit_list_is_all_known_names_and_names_the_body_abilities_this_robot_has():
    from maipai_bot_host import capabilities
    names = home_report.declared_capabilities(False)
    assert names is not None and capabilities.validate(names)
    assert {"camera", "motion", "touch", "power", "state_report"} <= set(names)
    assert "face_display" not in names                  # only when the eyes board is really there


def test_the_frame_carries_the_declared_capabilities_and_leaves_them_out_when_unknown():
    body = home_report.frame(False, False, False, None, None, None, capabilities=["camera", "power"])
    assert body["capabilities"] == ["camera", "power"]
    assert "capabilities" not in home_report.frame(False, False, False, None, None, None)
    assert "capabilities" not in home_report.frame(False, False, False, None, None, None, capabilities=None)


def test_the_check_reads_the_same_list_the_robot_sends():
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[2]
    check = (root / "scripts" / "check-extra.sh").read_text()
    assert "agent/capabilities.txt" in check and not (root / "docs" / "design" / "agent-capabilities.txt").exists()


def test_the_running_agents_state_frame_carries_the_capabilities_and_adds_the_face_with_the_eyes(monkeypatch):
    import types

    import agent_service as service

    stub = types.SimpleNamespace(home=None, last_asleep=False, voice_state=None, reconnecting=lambda: False, daemon_version=lambda: "1.16.0")
    monkeypatch.setattr(service, "read_power", lambda *a, **k: None)
    monkeypatch.setattr(service, "SYSTEM", types.SimpleNamespace(read=lambda: {}))
    monkeypatch.setattr(service, "GUARD", types.SimpleNamespace(motors=[]))
    monkeypatch.setattr(service, "EYES_DEVICE", [])
    without = service.Companion.state_frame(stub)
    assert "face_display" not in without["capabilities"] and {"camera", "motion", "touch", "power"} <= set(without["capabilities"])
    assert without["daemon_version"] == "1.16.0"
    monkeypatch.setattr(service, "EYES_DEVICE", [types.SimpleNamespace(ok=True)])
    assert "face_display" in service.Companion.state_frame(stub)["capabilities"]
    monkeypatch.setattr(service, "EYES_DEVICE", [types.SimpleNamespace(ok=False)])
    assert "face_display" not in service.Companion.state_frame(stub)["capabilities"]
