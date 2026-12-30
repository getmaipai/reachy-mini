"""H10: motor temperature is read inside the daemon, shown on the health panel, and a hot motor is rested."""
import json
import time

import pytest

import governed_daemon as gd
import home_report
import thermal_shed


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


class Motors:
    """Three motors that answer a read of register 146 (present temperature, one byte, degrees C)."""

    def __init__(self):
        self.temps = {10: 40, 11: 40, 12: 40}
        self.reads = []
        self.fail = False

    def get_motor_name_id(self):
        return {"body_rotation": 10, "stewart_1": 11, "stewart_2": 12}

    def async_read_raw_bytes(self, motor_id, address, length):
        self.reads.append((motor_id, address, length))
        if self.fail:
            raise RuntimeError("Motor communication error")
        return [self.temps[motor_id]]


def watch(tmp_path):
    clock, motors = Clock(), Motors()
    return gd.MotorTempWatch(motors, clock=clock, wall=lambda: 1_000_000.0, path=str(tmp_path / "temps.json")), clock, motors


def rounds(temps, clock, n=3):
    for _ in range(n):
        temps.tick()
        clock.now += gd.MOTOR_TEMP_EVERY_S


def saved(tmp_path):
    gd._disk_jobs.join()
    return json.loads((tmp_path / "temps.json").read_text())


def test_plan_h10_the_daemon_reads_one_motor_at_a_time_and_writes_them(tmp_path):
    temps, clock, motors = watch(tmp_path)
    temps.tick()
    temps.tick()
    assert motors.reads == [(10, 146, 1)]
    clock.now += gd.MOTOR_TEMP_EVERY_S
    rounds(temps, clock, 2)
    data = saved(tmp_path)
    assert [m["name"] for m in data["motors"]] == ["body rotation", "stewart 1", "stewart 2"]
    assert data["motors"][0] == {"name": "body rotation", "celsius": 40.0, "hot_threshold_c": gd.MOTOR_HOT_C}
    assert data["hot"] is False and data["at"] == 1_000_000.0


def test_plan_h10_a_hot_motor_stays_hot_until_it_has_cooled(tmp_path):
    temps, clock, motors = watch(tmp_path)
    motors.temps[11] = int(gd.MOTOR_HOT_C)
    rounds(temps, clock)
    assert temps.hot
    motors.temps[11] = int(gd.MOTOR_COOL_C)
    rounds(temps, clock)
    assert temps.hot
    motors.temps[11] = int(gd.MOTOR_COOL_C) - 1
    rounds(temps, clock)
    assert not temps.hot and saved(tmp_path)["hot"] is False


def test_plan_h10_a_failed_read_never_raises_and_old_readings_are_dropped(tmp_path):
    temps, clock, motors = watch(tmp_path)
    motors.temps[11] = 65
    rounds(temps, clock)
    motors.fail = True
    clock.now += gd.MOTOR_TEMP_STALE_S + 1
    temps.tick()
    assert not temps.hot


def test_plan_h10_a_hot_motor_slows_every_motor(tmp_path):
    class Governed:
        def __init__(self):
            self.on = {}

        def condition(self, name, on):
            self.on[name] = on

    class Power:
        state = "plugged"

    temps, clock, motors = watch(tmp_path)
    motors.temps[10] = 65
    rounds(temps, clock)
    controller = Governed()
    gd.ConditionWatch(controller, Power(), clock, flag=str(tmp_path / "none"), temps=temps).tick()
    assert controller.on["hot"] is True


def temp_file(tmp_path, hot, at=None, celsius=65.0):
    path = tmp_path / "temps.json"
    path.write_text(json.dumps({"at": time.time() if at is None else at, "hot": hot,
                                "motors": [{"name": "stewart 1", "celsius": celsius, "hot_threshold_c": 60.0}]}))
    return str(path)


class CoolComputer:
    def poll(self):
        class State:
            idle_still = gestures_suspended = fault = False
        return State()


def test_plan_h10_a_hot_motor_holds_idle_and_gestures_and_old_news_does_not(tmp_path, monkeypatch):
    shed = thermal_shed.ThermalShed(monitor=CoolComputer())
    monkeypatch.setattr(thermal_shed, "MOTOR_TEMP_FILE", temp_file(tmp_path, True))
    assert shed.motor_hot and shed.idle_still and shed.gestures_suspended and not shed.fault
    temp_file(tmp_path, True, at=time.time() - 120)
    assert not (shed.motor_hot or shed.idle_still or shed.gestures_suspended)


def test_plan_h10_a_hot_motor_shortens_the_quiet_time_before_it_lies_down(tmp_path, monkeypatch):
    import agent_service

    monkeypatch.setattr(thermal_shed, "MOTOR_TEMP_FILE", temp_file(tmp_path, True))
    monkeypatch.setattr(thermal_shed, "SHED", thermal_shed.ThermalShed(monitor=CoolComputer()))
    monkeypatch.setattr(agent_service, "AUTO_SLEEP_MIN", 10.0)
    assert agent_service.quiet_sleep_minutes() == agent_service.MOTOR_REST_QUIET_MIN
    monkeypatch.setattr(agent_service, "AUTO_SLEEP_MIN", 0.0)
    assert agent_service.quiet_sleep_minutes() == 0.0


def test_plan_h10_the_health_record_shows_each_motor_temperature(tmp_path, monkeypatch):
    import agent_service

    monkeypatch.setattr(thermal_shed, "MOTOR_TEMP_FILE", temp_file(tmp_path, True))
    system = agent_service.SYSTEM.read()
    record = home_report.health_record(None, system, [], time.time())
    assert record["motor_temperatures"] == [{"name": "stewart 1", "celsius": 65.0, "hot_threshold_c": 60.0, "hot": True}]
    assert record["state"] == "warn"
    assert "motor_temperature" in home_report.declared_capabilities(False)
