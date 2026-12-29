"""Every motor write of Pollen's daemon passes the one governor: head, body, both antennas, whoever asked."""
import asyncio
import importlib.util
import math
import random
import sys
import time
from types import SimpleNamespace

import numpy as np
import pytest

import governed_daemon as gd
import joint_limits

if importlib.util.find_spec("reachy_mini") is None:
    pytest.skip("Pollen's library is not installed here", allow_module_level=True)


@pytest.fixture(autouse=True)
def pollens_library():
    """The real library, for these tests only: the rest of the kit's tests run on stand-ins and must not inherit it."""
    before = dict(sys.modules)
    sys.modules.pop("serial", None)             # conftest's stand-in is too thin for it to import
    yield
    for name in [n for n in sys.modules if n.split(".")[0] in ("reachy_mini", "serial") and n not in before]:
        del sys.modules[name]
    if "serial" in before:
        sys.modules["serial"] = before["serial"]


class Clock:
    def __init__(self):
        self.now = 50.0

    def __call__(self):
        return self.now


class Controller:
    """Pollen's motor controller: it goes exactly where it is told, at once, and records every write."""

    def __init__(self):
        self.body, self.stewart, self.antennas = 0.0, [0.0] * 6, [0.0, 0.0]
        self.raw = []

    def get_last_position(self):
        return SimpleNamespace(body_yaw=self.body, stewart=list(self.stewart), antennas=list(self.antennas))

    def set_stewart_platform_position(self, values):
        self.stewart = list(values)

    def set_body_rotation(self, value):
        self.body = float(value)

    def set_antennas_positions(self, values):
        self.antennas = list(values)

    def enable_torque(self):
        pass

    def disable_torque(self):
        pass

    def write_raw_packet(self, packet):
        self.raw.append(packet)

    def set_wheels_speed(self, value):
        raise AssertionError("an undeclared actuator reached the motors")


class Backend:
    def __init__(self):
        self.c = Controller()
        self.want = [0.0] * 7
        self.want_antennas = [0.0, 0.0]

    def _update(self):
        self.c.set_stewart_platform_position(self.want[1:])
        self.c.set_body_rotation(self.want[0])
        self.c.set_antennas_positions(self.want_antennas)

    def enable_motors(self):
        present = self.c.get_last_position()
        self.c.set_stewart_platform_position(present.stewart)
        self.c.set_body_rotation(present.body_yaw)
        self.c.set_antennas_positions(present.antennas)
        self.c.enable_torque()

    def disable_motors(self):
        self.c.disable_torque()

    def set_motor_torque_ids(self, ids, on):
        pass

    def set_head_operation_mode(self, mode):
        pass

    def set_antennas_operation_mode(self, mode):
        pass

    async def goto_target(self, *args, **kwargs):
        self.want_antennas = [math.radians(175), math.radians(-175)]


@pytest.fixture(autouse=True)
def no_handling_flag(tmp_path, monkeypatch):
    """The handling flag of these tests is their own file, never the one a real agent on this machine keeps."""
    monkeypatch.setattr(gd, "HANDLED_FLAG", str(tmp_path / "maipai-handled"))


def make():
    clock = Clock()

    class Wired(Backend):
        pass

    gd.apply(Wired, clock=clock)
    return Wired(), clock


def speeds(backend, before, dt):
    now = [backend.c._real.body, *backend.c._real.stewart, *backend.c._real.antennas]
    return [abs(math.degrees(a - b)) / dt for a, b in zip(now, before)], now


def test_the_declaration_covers_every_joint_and_nothing_else():
    assert [a.name for a in gd.ACTUATORS] == ["body_yaw", "stewart_1", "stewart_2", "stewart_3", "stewart_4", "stewart_5",
                                              "stewart_6", "right_antenna", "left_antenna"]
    assert {a.name: (a.max_speed, a.max_accel, a.max_lead) for a in gd.ACTUATORS} == {
        n: (l.speed, l.accel, l.lead) for n, l in joint_limits.LIMITS.items()}           # every limit is the joint table's
    assert gd.MAX_DEG_PER_S == 120.0 and gd.PROFILES == ()                               # the head as a whole; no exception exists today


@pytest.mark.parametrize("seed", range(5))
def test_no_target_of_any_app_moves_a_joint_too_fast(seed):
    rng = random.Random(seed)
    backend, clock = make()
    backend._update()
    before = [0.0] * 9
    for tick in range(600):
        if tick % 25 == 0:
            backend.want = [math.radians(rng.uniform(-60, 60))] + [math.radians(rng.uniform(-30, 30)) for _ in range(6)]
            backend.want_antennas = [math.radians(rng.uniform(-175, 175)) for _ in range(2)]
        clock.now += 0.02
        backend._update()
        seen, before = speeds(backend, before, 0.02)
        assert max(seen) <= gd.MAX_DEG_PER_S + 1e-6


def test_antennas_take_time_to_cross():
    backend, clock = make()
    backend._update()
    backend.want_antennas = [math.radians(175), math.radians(-175)]
    for _ in range(50):                      # 1 s
        clock.now += 0.02
        backend._update()
    assert abs(math.degrees(backend.c._real.antennas[0])) <= gd.MAX_DEG_PER_S * 1.0 + 1e-6


def test_the_head_turns_no_faster_than_the_ceiling():
    """Yaw needs little motor travel per head degree, so a motor limit alone lets the head turn about 200 deg/s."""
    from reachy_mini.kinematics import AnalyticalKinematics
    from scipy.spatial.transform import Rotation as R
    kin, reader = AnalyticalKinematics(), AnalyticalKinematics()
    pose = np.eye(4)
    pose[:3, :3] = R.from_euler("z", 40, degrees=True).as_matrix()
    level = np.array(kin.ik(np.eye(4), body_yaw=0.0))
    turned = np.array(kin.ik(pose, body_yaw=0.0))
    backend, clock = make()
    backend.c._real.stewart = list(level[1:])
    backend.want = list(level)
    backend._update()
    backend.want = list(turned)
    last = reader.fk(np.array([backend.c._real.body, *backend.c._real.stewart]), no_iterations=20)
    for _ in range(100):
        clock.now += 0.02
        backend._update()
        now = reader.fk(np.array([backend.c._real.body, *backend.c._real.stewart]), no_iterations=20)
        angle = math.degrees(np.linalg.norm(R.from_matrix(now[:3, :3] @ last[:3, :3].T).as_rotvec()))
        assert angle <= gd.MAX_DEG_PER_S * 0.02 * 1.1
        last = now
    assert math.degrees(np.linalg.norm(R.from_matrix(last[:3, :3]).as_rotvec())) > 30.0


def test_enabling_after_someone_moved_the_limp_robot_does_not_snap_it_back():
    backend, clock = make()
    backend._update()
    backend.disable_motors()
    backend.c._real.antennas = [2.0, -2.0]         # moved by hand
    clock.now += 0.05
    backend.enable_motors()
    assert backend.c._real.antennas == pytest.approx([2.0, -2.0])


def test_a_raw_packet_or_an_undeclared_actuator_is_refused():
    backend, _ = make()
    with pytest.raises(gd.Refused):
        backend.c.write_raw_packet(b"\xff")
    with pytest.raises(gd.Refused):
        backend.c.set_wheels_speed(1.0)


def test_a_pollen_goto_waits_until_the_governed_move_has_arrived():
    """goto_sleep turns the motors off right after its goto: it must not do that while the motors are still on the way."""
    backend, clock = make()
    backend._update()

    async def run():
        async def ticks():
            while True:
                clock.now += 0.02
                backend._update()
                await asyncio.sleep(0)

        ticking = asyncio.ensure_future(ticks())
        await backend.goto_target()
        ticking.cancel()

    asyncio.run(run())
    assert math.degrees(backend.c._real.antennas[0]) == pytest.approx(175, abs=1.0)


def test_a_daemon_it_does_not_recognize_is_refused():
    class Other:
        pass

    with pytest.raises(gd.Refused, match="_update"):
        gd.apply(Other)


def test_the_measured_speed_is_logged(caplog):
    backend, clock = make()
    backend._update()
    backend.want_antennas = [3.0, -3.0]
    with caplog.at_level("INFO", logger="maipai.governor"):
        for _ in range(400):
            clock.now += 0.02
            backend._update()
    assert "right_antenna" in caplog.text and "measured" in caplog.text


def test_one_failed_motor_read_does_not_stop_the_motor_loop():
    """Pollen's loop forgives a read that fails for under a second. The governor's own read sits outside that, so it must forgive too:
    one serial hiccup used to end the loop with "Motor communication error" until somebody restarted the daemon (2026-12-19)."""
    backend, clock = make()
    backend.want_antennas = [1.0, -1.0]
    backend._update()
    real, read = backend.c._real, backend.c._real.get_last_position
    fail = [True]

    def flaky():
        if fail[0]:
            raise RuntimeError("Motor communication error! Check connections and power supply.")
        return read()

    real.get_last_position = flaky
    for _ in range(5):
        clock.now += 0.02
        backend._update()                       # must not raise
    fail[0] = False
    before = list(real.antennas)
    clock.now += 0.02
    backend._update()
    assert real.antennas != before              # and it goes on moving afterwards


def test_stale_read_stops_writes_after_half_a_second():
    """AH1."""
    backend, clock = make()
    backend._update()
    real = backend.c._real
    read = real.get_last_position
    backend.want_antennas = [1.0, -1.0]

    def failed():
        raise RuntimeError("read failed")

    real.get_last_position = failed
    for _ in range(24):
        clock.now += 0.02
        backend._update()
    writes = (list(real.antennas), list(real.stewart), real.body)
    clock.now += 0.02
    backend._update()
    assert (real.antennas, real.stewart, real.body) == writes


def test_slow_fsync_does_not_hold_a_motor_tick(tmp_path, monkeypatch):
    """F20."""
    clock = Clock()

    class PowerController:
        def get_motor_name_id(self):
            return {"a": 1, "b": 2, "c": 3}

        def async_read_raw_bytes(self, motor_id, address, count):
            return (73).to_bytes(2, "little", signed=True)

    watch = gd.PowerWatch(PowerController(), clock, path=str(tmp_path / "power.json"),
                          history=str(tmp_path / "history.csv"), uptime=lambda: 1.0)
    monkeypatch.setattr(gd.os, "fsync", lambda fd: time.sleep(0.2))
    started = time.monotonic()
    watch.tick()
    assert time.monotonic() - started < 0.025


def test_a_target_that_is_not_a_number_is_dropped_not_fatal():
    backend, clock = make()
    backend._update()
    backend.want_antennas = [float("nan"), 0.5]
    for _ in range(3):
        clock.now += 0.02
        backend._update()
    assert all(math.isfinite(v) for v in backend.c._real.antennas)


def test_the_head_turn_measure_solves_a_pose_once_and_agrees_with_pollens_kinematics():
    from reachy_mini.kinematics import AnalyticalKinematics
    from scipy.spatial.transform import Rotation as R
    measure, k = gd.head_turn(), AnalyticalKinematics()
    rot = lambda p: R.from_matrix(np.array(k.fk(np.radians([p[n] for n in gd.HEAD]), no_iterations=20))[:3, :3])
    rng = random.Random(3)
    a = {n: 0.0 for n in gd.HEAD}
    for _ in range(40):
        b = {n: max(-25.0, min(25.0, a[n] + rng.gauss(0, 0.8))) for n in gd.HEAD}
        assert measure(a, b) == pytest.approx(math.degrees((rot(b) * rot(a).inv()).magnitude()), rel=1e-2, abs=1e-3)
        a = b
    solved = measure.solves
    for _ in range(8):                          # the governor's shrink loop: the same start, eight candidate ends
        measure(a, {n: v + 0.1 for n, v in a.items()})
    assert measure.solves - solved <= 9


def test_a_stalled_loop_does_not_buy_a_big_step_and_does_not_stop_the_move():
    """A late tick used to be paid back in one step (up to 0.1 s of travel at once), which the motor ran at 280 to 430 degrees a
    second: a turn of jolts (measured on the robot, 2026-12-19). Time lost in a stall is lost; the move carries on at its speed."""
    backend, clock = make()
    backend._update()
    backend.want_antennas = [3.0, -3.0]
    real = backend.c._real
    for _ in range(40):                         # up to speed
        clock.now += 0.02
        backend._update()
    before = math.degrees(real.antennas[0])
    clock.now += 0.1                            # the loop stalls for five ticks
    backend._update()
    jolt = math.degrees(real.antennas[0]) - before
    assert jolt <= joint_limits.ANTENNA.speed * 0.03 * 1.05          # about 1.9 degrees at the old 120, not the 6 a 0.1 s stall used to buy
    before = math.degrees(real.antennas[0])
    clock.now += 0.02
    backend._update()
    assert math.degrees(real.antennas[0]) - before >= 0.9 * joint_limits.ANTENNA.speed * 0.02     # still at speed, not started again from rest


def test_the_logged_measured_speed_is_not_inflated_by_two_writes_close_together(caplog):
    backend, clock = make()
    backend._update()
    backend.want_antennas = [3.0, -3.0]
    with caplog.at_level("INFO", logger="maipai.governor"):
        for _ in range(400):
            clock.now += 0.0195
            backend._update()
            clock.now += 0.0005                 # a write from outside the loop, half a millisecond later
            backend.c.set_antennas_positions(backend.want_antennas)
    speeds = [float(v) for line in caplog.text.splitlines() if "measured" in line
              for v in __import__("re").findall(r"antenna': ([0-9.]+)", line.split("measured")[1])]
    assert speeds and max(speeds) <= 1.3 * gd.MAX_DEG_PER_S


def run(backend, clock, ticks, before):
    """Run the motor loop and return the fastest joint speed seen and where the joints ended."""
    top = 0.0
    for _ in range(ticks):
        clock.now += 0.02
        backend._update()
        seen, before = speeds(backend, before, 0.02)
        top = max(top, *seen)
    return top, before


def test_a_low_battery_halves_every_motor_speed_until_it_recovers(caplog):
    """Owner, 2026-12-22: one place slows the motors for low battery. The power reading sets the shared low_battery condition."""
    caplog.set_level("INFO", logger="maipai.governor")
    backend, clock = make()
    backend._update()
    backend.power.state = "low"
    _, at = run(backend, clock, 10, [0.0] * 9)             # the condition watch looks five times a second
    backend.want_antennas = [math.radians(170), math.radians(-170)]
    top, at = run(backend, clock, 100, at)
    assert top == pytest.approx(joint_limits.ANTENNA.speed / 2, abs=0.5)
    assert backend.c._governor.conditions() == {"low_battery": 0.5}
    backend.power.state = "battery"
    _, at = run(backend, clock, 10, at)
    backend.want_antennas = [math.radians(-170), math.radians(170)]
    top, _ = run(backend, clock, 100, at)
    assert top == pytest.approx(joint_limits.ANTENNA.speed, abs=0.5)
    assert backend.c._governor.conditions() == {}
    lines = [r.getMessage() for r in caplog.records if "condition" in r.getMessage()]
    assert len(lines) == 2 and "low_battery on" in lines[0] and "50%" in lines[0] and "low_battery off" in lines[1]


def test_a_held_robot_is_not_moved_by_anyone_until_it_is_put_down(tmp_path):
    """The handling watch's flag sets the shared held condition: whatever asks, no motor is sent anywhere new."""
    backend, clock = make()
    backend._update()
    backend.want = [math.radians(40)] + [math.radians(20)] * 6
    _, at = run(backend, clock, 10, [0.0] * 9)
    open(gd.HANDLED_FLAG, "w").close()
    clock.now += gd.CONDITION_EVERY_S
    backend._update()
    _, at = speeds(backend, at, 0.02)
    top, at = run(backend, clock, 100, at)
    assert top == 0.0 and "held" in backend.c._governor.conditions()
    (tmp_path / "maipai-handled").unlink()
    top, _ = run(backend, clock, 100, at)
    assert top > 10.0 and backend.c._governor.conditions() == {}
