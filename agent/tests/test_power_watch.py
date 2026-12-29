"""The motor voltage, read inside the daemon every few seconds, says whether the robot is plugged in, on battery or low.

Owner, 2026-12-20: sense plugged in or not, and at least a low battery. The robot has no battery gauge; the motors report their input
voltage (register 144, tenths of a volt). Measured: asleep, plugged in 7.3 V; asleep, unplugged 6.6 V.
"""
import json
import struct

import pytest

import governed_daemon as gd


@pytest.fixture(autouse=True)
def wait_for_status_writes():
    yield
    gd._disk_jobs.join()


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


class Motors:
    """Nine motors that answer a read of register 144 with a voltage in tenths of a volt."""

    def __init__(self, tenths):
        self.tenths = tenths
        self.reads = []
        self.fail = False

    def get_motor_name_id(self):
        return {f"motor_{n}": n for n in range(10, 19)}

    def async_read_raw_bytes(self, motor_id, address, length):
        self.reads.append((motor_id, address, length))
        if self.fail:
            raise RuntimeError("Motor communication error")
        return list(struct.pack("<h", self.tenths[motor_id] if isinstance(self.tenths, dict) else self.tenths))


def watch(tmp_path, tenths):
    clock, motors = Clock(), Motors(tenths)
    return gd.PowerWatch(motors, clock=clock, wall=lambda: 1_000_000.0, path=str(tmp_path / "power.json")), clock, motors


def saved(tmp_path):
    gd._disk_jobs.join()
    return json.loads((tmp_path / "power.json").read_text())


def test_it_reads_the_input_voltage_register_and_writes_volts_and_state(tmp_path):
    power, clock, motors = watch(tmp_path, 73)
    power.tick()
    assert motors.reads and all(r[1:] == (144, 2) for r in motors.reads)
    assert saved(tmp_path)["volts"] == pytest.approx(7.3) and saved(tmp_path)["state"] == "plugged"
    assert saved(tmp_path)["at"] == 1_000_000.0


def test_it_reads_a_few_motors_every_ten_seconds_not_every_tick(tmp_path):
    power, clock, motors = watch(tmp_path, 73)
    power.tick()
    first = len(motors.reads)
    assert 1 <= first <= 3
    for _ in range(100):
        clock.now += 0.02
        power.tick()
    assert len(motors.reads) == first
    clock.now += gd.POWER_EVERY_S
    power.tick()
    assert len(motors.reads) == 2 * first


@pytest.mark.parametrize("tenths,state", [(73, "plugged"), (66, "battery"), (62, "low"), (70, "plugged")])
def test_the_state_follows_the_voltage(tmp_path, tenths, state):
    power, clock, _ = watch(tmp_path, tenths)
    power.tick()
    assert saved(tmp_path)["state"] == state


def test_one_odd_motor_does_not_decide_the_state(tmp_path):
    ids = {n: 73 for n in range(10, 19)}
    ids[10] = 40                                           # a bad read on the first motor
    power, _, _ = watch(tmp_path, ids)
    power.tick()
    assert saved(tmp_path)["state"] == "plugged"


def test_the_state_does_not_flap_at_a_threshold(tmp_path):
    power, clock, motors = watch(tmp_path, 73)
    power.tick()
    states = []
    for tenths in (69, 71, 69, 70, 69, 66, 69, 68, 69, 70):
        motors.tenths = tenths
        clock.now += gd.POWER_EVERY_S
        power.tick()
        states.append(saved(tmp_path)["state"])
    assert states[:5] == ["plugged"] * 5                    # 6.9 to 7.0 stays plugged
    assert states[5] == "battery" and states[6] == "battery"    # once on battery, 6.9 does not flip it back
    assert states[-1] == "plugged"


def test_low_has_to_recover_a_little_before_it_clears(tmp_path):
    power, clock, motors = watch(tmp_path, 62)
    power.tick()
    assert saved(tmp_path)["state"] == "low"
    motors.tenths = 64
    clock.now += gd.POWER_EVERY_S
    power.tick()
    assert saved(tmp_path)["state"] == "low"
    motors.tenths = 66
    clock.now += gd.POWER_EVERY_S
    power.tick()
    assert saved(tmp_path)["state"] == "battery"


def test_a_failing_read_never_reaches_the_motor_loop(tmp_path, caplog):
    power, clock, motors = watch(tmp_path, 73)
    motors.fail = True
    for _ in range(30):
        clock.now += gd.POWER_EVERY_S
        power.tick()                                       # must not raise
    assert not (tmp_path / "power.json").exists()
    assert len([r for r in caplog.records if "voltage" in r.getMessage()]) <= 6    # not a line every ten seconds


def test_the_agent_logs_a_power_change_once_and_ignores_an_old_file(tmp_path):
    import agent_service
    path = tmp_path / "power.json"
    path.write_text(json.dumps({"volts": 7.3, "state": "plugged", "at": 1000.0}))
    state, line = agent_service.power_change(None, str(path), now=1005.0)
    assert state == "plugged" and "plugged in" in line and "7.3" in line
    assert agent_service.power_change(state, str(path), now=1010.0) == ("plugged", None)       # no repeat
    path.write_text(json.dumps({"volts": 6.2, "state": "low", "at": 1020.0}))
    state, line = agent_service.power_change(state, str(path), now=1025.0)
    assert state == "low" and "low battery" in line and "plug it in" in line
    assert agent_service.power_change(state, str(path), now=1300.0) == ("low", None)           # a stale file says nothing new
    assert agent_service.power_change("low", str(tmp_path / "none.json"), now=1.0) == ("low", None)


def test_a_history_row_is_kept_every_minute_for_a_discharge_curve(tmp_path):
    clock, motors = Clock(), Motors(73)
    uptime = iter(range(1000, 10_000, 10))
    power = gd.PowerWatch(motors, clock=clock, wall=lambda: 1_000_000.0, path=str(tmp_path / "power.json"),
                          history=str(tmp_path / "power.csv"), uptime=lambda: next(uptime))
    for _ in range(14):                                   # 140 s of ten second ticks
        power.tick()
        clock.now += gd.POWER_EVERY_S
    gd._disk_jobs.join()
    rows = (tmp_path / "power.csv").read_text().splitlines()
    assert rows[0] == "wall_epoch,uptime_s,volts,volts_min,volts_max,state"
    assert 3 <= len(rows) <= 4                            # a header and a row each POWER_LOG_S, none per sample
    assert rows[1].split(",")[2:] == ["7.3", "7.3", "7.3", "plugged"]


def test_a_history_that_cannot_be_written_never_stops_the_watch(tmp_path):
    power = gd.PowerWatch(Motors(73), clock=Clock(), wall=lambda: 1.0, path=str(tmp_path / "power.json"),
                          history=str(tmp_path / "no" / "such" / "power.csv"))
    power.tick()
    gd._disk_jobs.join()
    assert json.loads((tmp_path / "power.json").read_text())["state"] == "plugged"


class Conditions:
    """The governed controller, as far as the condition watch knows it."""

    def __init__(self):
        self.calls = []

    def condition(self, name, on):
        self.calls.append((name, on))


def test_low_power_and_the_handling_flag_become_the_shared_conditions(tmp_path):
    power, clock, motors = watch(tmp_path, 62)
    controller, flag = Conditions(), tmp_path / "handled"
    conditions = gd.ConditionWatch(controller, power, clock=clock, flag=str(flag))
    conditions.tick()
    assert controller.calls == [("low_battery", False), ("held", False)]        # nothing read yet: nothing is slowed
    power.tick()
    flag.write_text("")
    conditions.tick()                                                           # looked at five times a second, not every tick
    assert len(controller.calls) == 2
    clock.now += gd.CONDITION_EVERY_S
    conditions.tick()
    assert controller.calls[2:] == [("low_battery", True), ("held", True)]
    motors.tenths = 73
    clock.now += gd.POWER_EVERY_S
    power.tick()
    flag.unlink()
    conditions.tick()
    assert controller.calls[4:] == [("low_battery", False), ("held", False)]


def test_the_condition_names_are_the_shared_ones():
    from maipai_bot_host.motion_governor import CONDITIONS
    assert {"low_battery", "held"} <= set(CONDITIONS)
    import inspect

    import handling_watch
    assert '"AGENT_HANDLING_FLAG", "/tmp/maipai-handled"' in inspect.getsource(handling_watch)     # the watch's file...
    assert '"AGENT_HANDLING_FLAG", "/tmp/maipai-handled"' in inspect.getsource(gd)                 # ...is the one the daemon reads
