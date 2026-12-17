"""Every motor write of Pollen's daemon passes the one governor: head, body, both antennas, whoever asked."""
import asyncio
import importlib.util
import math
import random
import sys
from types import SimpleNamespace

import numpy as np
import pytest

import governed_daemon as gd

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
    assert all(a.max_speed is None and a.max_accel is None for a in gd.ACTUATORS)     # all get the one maximum
    assert gd.MAX_DEG_PER_S == 60.0 and gd.PROFILES == ()                               # and no exception exists today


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
        assert max(seen) <= 60.0 + 1e-6


def test_antennas_take_time_to_cross():
    backend, clock = make()
    backend._update()
    backend.want_antennas = [math.radians(175), math.radians(-175)]
    for _ in range(100):                     # 2 s
        clock.now += 0.02
        backend._update()
    assert abs(math.degrees(backend.c._real.antennas[0])) <= 120.0 + 1e-6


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
        assert angle <= 60.0 * 0.02 * 1.1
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
