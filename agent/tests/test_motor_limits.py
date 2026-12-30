"""The hard motor limit, proved on a fake motor bus that records where every motor is against time.

The bus moves a motor toward its goal register at the motor's own top speed (600 degrees a second, far above any limit here) unless a
hand holds it, and keeps the goal register apart from the position, as the real motors do. So a snap to a stale goal, a command that ran
on while a hand held the antenna, and a move done in one tick all show up as a measured speed over the limit."""
import json
import logging
import math
import os
import pathlib
import threading
import time
from types import SimpleNamespace

import pytest

import governed_daemon as gd
import joint_limits
import motion_gate

MOTOR_TOP_DEG_S = 600.0
TICK = 0.02
JOINTS = ("body_yaw", "stewart_1", "stewart_2", "stewart_3", "stewart_4", "stewart_5", "stewart_6", "right_antenna", "left_antenna")


@pytest.fixture(autouse=True)
def wait_for_status_writes():
    yield
    gd._disk_jobs.join()


class Clock:
    def __init__(self):
        self.now = 50.0

    def __call__(self):
        return self.now


class Bus:
    """Pollen's motor controller as the motors behave: a goal register, a position that chases it, torque, and a hand."""

    def __init__(self):
        self.pos = {name: 0.0 for name in JOINTS}          # degrees
        self.goal = dict(self.pos)
        self.torque = {name: False for name in JOINTS}
        self.hand = {}                                      # joint -> degrees a hand holds it at
        self.writes = []                                    # (joint, degrees) of every goal write, in order
        self.events = []                                    # "profile <joint>" and "torque <joint>", in the order they happened
        self.ids = {"body_rotation": 10, **{f"stewart_{n}": 10 + n for n in range(1, 7)}, "right_antenna": 17, "left_antenna": 18}
        self.regs = {i: bytearray(256) for i in self.ids.values()}
        for regs in self.regs.values():
            regs[144:146] = (74).to_bytes(2, "little")      # 7.4 V on the input, so the power watch sees a plugged-in robot
        self.log = []                                       # (time, joint, position) after every advance
        self.t = 0.0
        self.lag = 0.0                                      # seconds the motor trails its goal (a first-order lag); 0: it chases at full speed

    def get_last_position(self):
        return SimpleNamespace(body_yaw=math.radians(self.pos["body_yaw"]), stewart=[math.radians(self.pos[f"stewart_{n}"]) for n in range(1, 7)],
                               antennas=[math.radians(self.pos["right_antenna"]), math.radians(self.pos["left_antenna"])])

    def _set(self, name, radians):
        self.goal[name] = math.degrees(radians)
        self.writes.append((name, self.goal[name]))

    def set_stewart_platform_position(self, values):
        for n, value in enumerate(values, 1):
            self._set(f"stewart_{n}", value)

    def set_body_rotation(self, value):
        self._set("body_yaw", value)

    def set_antennas_positions(self, values):
        self._set("right_antenna", values[0])
        self._set("left_antenna", values[1])

    def get_motor_name_id(self):
        return dict(self.ids)

    def async_read_raw_bytes(self, motor_id, addr, length):
        return list(self.regs[motor_id][addr:addr + length])

    def async_write_raw_bytes(self, motor_id, addr, data):
        self.regs[motor_id][addr:addr + len(data)] = bytes(data)
        self.events.append(f"profile {motor_id}")

    def _profile_deg_s(self, name):
        """The motor's own cap: its Profile Velocity register in degrees a second, or None while it is 0 (no cap)."""
        motor = joint_limits.MOTOR_NAME[name]
        units = int.from_bytes(self.regs[self.ids[motor]][112:116], "little")
        return units * joint_limits.VELOCITY_DEG_S_PER_UNIT if units else None

    def enable_torque(self):
        self.events.append("torque all")
        self.torque = {name: True for name in JOINTS}

    def disable_torque(self):
        self.torque = {name: False for name in JOINTS}

    def enable_antennas(self, on):
        self.events.append("torque antennas")
        self.torque["right_antenna"] = self.torque["left_antenna"] = bool(on)

    def enable_torque_on_ids(self, ids):
        self.events.append("torque ids")
        for name in ids:
            self.torque[name] = True

    def disable_torque_on_ids(self, ids):
        for name in ids:
            self.torque[name] = False

    def advance(self, dt):
        self.t += dt
        for name in JOINTS:
            if name in self.hand:
                self.pos[name] = self.hand[name]
            elif self.torque[name]:
                top = min(MOTOR_TOP_DEG_S, self._profile_deg_s(name) or MOTOR_TOP_DEG_S)
                want = self.goal[name] - self.pos[name]
                need = getattr(self, "need", {}).get(name, 0.0)      # a loaded position-only servo moves only by the error beyond its load
                want = math.copysign(max(0.0, abs(want) - need), want)
                want = want * min(1.0, dt / self.lag) if self.lag else want
                step = max(-top * dt, min(top * dt, want))
                self.pos[name] += step
            self.log.append((self.t, name, self.pos[name]))

    def worst_speed(self, name, since=0.0, window=0.0):
        """The fastest the motor moved: tick to tick, or (window > 0) the average over that many seconds, which is what an eye sees."""
        rows = [(t, p) for t, n, p in self.log if n == name and t >= since]
        gap = max(1, round(window / TICK))
        return max((abs(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(rows, rows[gap:])), default=0.0)


class Backend:
    """The parts of Pollen's RobotBackend the governor wraps, with Pollen's own order of calls."""

    def __init__(self):
        self.c = Bus()
        self.want = [0.0] * 7                               # body, stewart 1..6 (radians): what an app asks
        self.want_antennas = [0.0, 0.0]

    def _update(self):
        self.c.set_stewart_platform_position(self.want[1:])
        self.c.set_body_rotation(self.want[0])
        self.c.set_antennas_positions(self.want_antennas)

    def enable_motors(self):                                # Pollen pins the goals to the present pose, then enables
        present = self.c.get_last_position()
        self.c.set_stewart_platform_position(present.stewart)
        self.c.set_body_rotation(present.body_yaw)
        self.c.set_antennas_positions(present.antennas)
        self.c.enable_torque()

    def disable_motors(self):
        self.c.disable_torque()

    def set_motor_torque_ids(self, ids, on):               # Pollen does NOT pin here
        (self.c.enable_torque_on_ids if on else self.c.disable_torque_on_ids)(ids)

    def set_head_operation_mode(self, mode):
        pass

    def set_antennas_operation_mode(self, mode):
        if mode != 0:
            self.c.enable_antennas(True)                    # Pollen pins first here; the test proves the layer below does not need it
        else:
            self.c.enable_antennas(False)

    async def goto_target(self, *args, **kwargs):
        pass


@pytest.fixture(autouse=True)
def fakes(monkeypatch, tmp_path):
    monkeypatch.setattr(gd, "HANDLED_FLAG", str(tmp_path / "handled"))
    monkeypatch.setattr(gd, "BEAT_FILE", str(tmp_path / "beat.json"))
    monkeypatch.setattr(gd, "TRACE_FILE", str(tmp_path / "trace.json"))
    monkeypatch.setattr(gd, "CAPS_FILE", str(tmp_path / "caps.json"))
    monkeypatch.setattr(gd, "head_turn", lambda: (lambda before, after: max(abs(after[n] - before[n]) for n in gd.HEAD)))


def make():
    clock = Clock()

    class Wired(Backend):
        pass

    gd.apply(Wired, clock=clock)
    return Wired(), clock


def awake():
    """A robot with its torque on and at rest, as after a wake."""
    backend, clock = make()
    backend._update()
    backend.enable_motors()
    return backend, clock


def run(backend, clock, seconds, ask=None):
    for _ in range(int(seconds / TICK)):
        if ask:
            ask(backend)
        clock.now += TICK
        backend._update()
        backend.c._real.advance(TICK) if hasattr(backend.c, "_real") else backend.c.advance(TICK)


def bus(backend):
    return backend.c._real


def antenna_limit():
    return joint_limits.LIMITS["right_antenna"].speed


def test_the_antennas_have_the_most_conservative_limit_of_any_joint():
    antenna, head = joint_limits.LIMITS["right_antenna"], joint_limits.LIMITS["stewart_1"]
    assert joint_limits.LIMITS["left_antenna"] == antenna
    assert antenna.speed < head.speed and antenna.accel < head.accel and antenna.speed <= 60.0
    assert set(joint_limits.LIMITS) == set(JOINTS)


def test_an_antenna_held_by_a_hand_cannot_whip_when_the_hand_lets_go():
    """The owner turns the antenna to wake the robot: torque is on, the app wants it at rest, the hand holds it at 80 degrees."""
    backend, clock = make()
    backend._update()
    bus(backend).advance(TICK)
    backend.enable_motors()
    hand_at = 80.0
    bus(backend).hand["right_antenna"] = hand_at
    bus(backend).pos["right_antenna"] = hand_at
    bus(backend).advance(TICK)
    since = bus(backend).t                                  # the hand arriving is the person's move, not the motor's
    run(backend, clock, 3.0)                                # three seconds of the app asking for 0 while the hand holds it
    del bus(backend).hand["right_antenna"]                  # the hand lets go
    run(backend, clock, 4.0)
    # tick to tick, the motor may catch up the few degrees the command was ahead (the antenna's lead) in one step; apart from that one catch-up it
    # never goes faster than the limit
    catch_up = joint_limits.ANTENNA.lead + 1.5             # the few degrees the command was ahead, once, at the motor's own cap
    assert bus(backend).worst_speed("right_antenna", since, window=0.25) <= antenna_limit() * 1.05 + catch_up / 0.25
    assert bus(backend).worst_speed("right_antenna", since, window=1.0) <= antenna_limit() * 1.05 + catch_up / 1.0
    assert bus(backend).worst_speed("right_antenna", since) * TICK <= joint_limits.ANTENNA.lead + 1.0
    assert abs(bus(backend).pos["right_antenna"]) < 1.0     # and it came home


def test_torque_on_for_one_antenna_never_snaps_to_the_goal_it_had_before_it_was_turned_by_hand():
    """Pollen's per-motor torque call does not pin the goal to the present position. The layer under it must."""
    backend, clock = make()
    backend._update()
    run(backend, clock, 0.2)
    backend.c.disable_torque()
    bus(backend).pos["right_antenna"] = 90.0                # turned by hand with no torque: the goal register still says 0
    bus(backend).advance(TICK)
    backend.set_motor_torque_ids(["right_antenna"], True)
    run(backend, clock, 0.5)
    assert bus(backend).pos["right_antenna"] == pytest.approx(90.0, abs=antenna_limit() * 0.5 * 1.05)
    assert bus(backend).worst_speed("right_antenna", since=bus(backend).t - 0.5) <= antenna_limit() * 1.05


@pytest.mark.parametrize("enable", [lambda b: b.c.enable_torque(), lambda b: b.c.enable_antennas(True)])
def test_every_way_to_switch_torque_on_pins_the_goal_to_where_the_motor_is(enable):
    backend, clock = make()
    backend._update()
    backend.c.disable_torque()
    bus(backend).pos["left_antenna"] = -70.0
    bus(backend).advance(TICK)
    enable(backend)
    run(backend, clock, 0.5)
    assert abs(bus(backend).pos["left_antenna"] - (-70.0)) <= antenna_limit() * 0.5 * 1.05
    assert bus(backend).worst_speed("left_antenna", since=bus(backend).t - 0.5) <= antenna_limit() * 1.05


def test_a_governor_that_crashes_sends_nothing_to_the_motors(monkeypatch):
    backend, clock = awake()
    run(backend, clock, 0.2)
    sent = len(bus(backend).writes)

    def broken(self, *args, **kwargs):
        raise AttributeError("'MotionGovernor' object has no attribute 'conditions'")

    monkeypatch.setattr(gd.MotionGovernor, "step", broken)
    backend.want_antennas = [math.radians(170), math.radians(-170)]
    backend.want = [math.radians(40)] * 7
    for _ in range(25):
        clock.now += TICK
        with pytest.raises(AttributeError):
            backend._update()
    with pytest.raises(AttributeError):
        backend.c.set_antennas_positions([math.radians(170), 0.0])
    assert len(bus(backend).writes) == sent


def test_a_clock_that_jumps_cannot_shorten_a_move():
    backend, clock = awake()
    run(backend, clock, 0.2)
    backend.want_antennas = [math.radians(170), math.radians(-170)]
    run(backend, clock, 0.1)
    clock.now += 3600.0                                     # the system clock jumps an hour between two ticks
    run(backend, clock, 0.1)
    clock.now -= 7200.0                                     # and back two
    run(backend, clock, 3.0)
    assert bus(backend).worst_speed("right_antenna") <= antenna_limit() * 1.05
    assert bus(backend).worst_speed("left_antenna") <= antenna_limit() * 1.05


@pytest.mark.parametrize("joint,index", [("right_antenna", 7), ("left_antenna", 8)])
def test_an_over_fast_request_from_any_path_is_stretched_and_the_log_says_so(joint, index, caplog):
    backend, clock = awake()
    run(backend, clock, 0.2)
    caplog.set_level(logging.INFO, logger="maipai.governor")
    backend.want_antennas = [math.radians(170), math.radians(-170)]      # 170 degrees in one tick
    run(backend, clock, 8.0)
    assert bus(backend).worst_speed(joint) <= antenna_limit() * 1.05
    assert abs(bus(backend).pos[joint]) == pytest.approx(170.0, abs=1.0)           # it got there: stretched, not dropped
    lines = [r.getMessage() for r in caplog.records if "stretched" in r.getMessage() and joint in r.getMessage()]
    assert lines, "no log line said the move was stretched"
    assert f"{antenna_limit():.0f} deg/s" in lines[0] and "asked" in lines[0]


def test_a_sleep_sized_move_is_not_slowed_to_a_crawl_by_the_motor_trailing_its_command(caplog):
    """2026-12-25: the stop-time sleep (165 degrees) took 26 s, not 3: tracking lag beat the 4 degree lead, so the command was reset every tick."""
    backend, clock = awake()
    bus(backend).lag = 0.12            # the robot's own gaps in the journal (5 deg at 60, 10 to 13 at 115 deg/s) mean 0.08 to 0.1 s
    run(backend, clock, 0.2)
    caplog.set_level(logging.INFO, logger="maipai.governor")
    backend.want_antennas = [math.radians(165), math.radians(-165)]
    arrived = None
    for i in range(int(8.0 / TICK)):
        run(backend, clock, TICK)
        if arrived is None and abs(bus(backend).pos["right_antenna"] - 165.0) < 3.0:
            arrived = i * TICK
    assert arrived is not None and arrived < 5.0, f"arrived after {arrived}"
    assert not [r for r in caplog.records if "held or pushed" in r.getMessage()]
    assert bus(backend).worst_speed("right_antenna", window=0.5) <= antenna_limit() * 1.05


def test_the_head_and_body_keep_their_own_limits():
    backend, clock = awake()
    run(backend, clock, 0.2)
    backend.want = [math.radians(60)] + [math.radians(30)] * 6
    run(backend, clock, 3.0)
    assert bus(backend).worst_speed("body_yaw") <= joint_limits.LIMITS["body_yaw"].speed * 1.05
    assert bus(backend).worst_speed("stewart_1") <= joint_limits.LIMITS["stewart_1"].speed * 1.05


def test_applying_the_governor_twice_wraps_the_motors_once():
    """Pollen's backend file on the robot carries the patch twice (an old kit name and the agent name): it must still be one governor."""
    clock = Clock()

    class Wired(Backend):
        pass

    gd.apply(Wired, clock=clock)
    gd.apply(Wired, clock=clock)
    backend = Wired()
    assert type(backend.c).__name__ == "GovernedController" and type(backend.c._real).__name__ == "Bus"


def beat_file(tmp_path, age):
    path = tmp_path / "gate-beat.json"
    path.write_text(json.dumps({"at": time.time() - age, "pid": os.getpid()}))
    return str(path)


def test_the_agent_sends_no_move_when_the_governor_is_not_beating(tmp_path):
    backend_file = tmp_path / "backend.py"
    backend_file.write_text(motion_gate.GOVERNOR_MARK)
    assert motion_gate.governed(str(backend_file), beat_file(tmp_path, 0.5)) is True
    assert motion_gate.governed(str(backend_file), beat_file(tmp_path, 60.0)) is False      # the loop stopped: stale
    assert motion_gate.governed(str(backend_file), str(tmp_path / "missing.json")) is False  # never started
    backend_file.write_text("no mark")
    assert motion_gate.governed(str(backend_file), beat_file(tmp_path, 0.5)) is False      # not even installed
    sent = []
    gate = motion_gate.Gate(lambda *a: sent.append(a), governed=lambda: False)
    for path in (motion_gate.GOTO, motion_gate.WAKE_UP, motion_gate.SLEEP, motion_gate.ENABLE):
        with pytest.raises(motion_gate.MoveRefused):
            gate.call(path, {"duration": 1.0})
    assert sent == []
    gate.call(motion_gate.DISABLE)                                                          # torque off is always allowed
    assert len(sent) == 1


def test_the_daemon_writes_a_beat_the_gate_can_read(tmp_path):
    backend, clock = make()
    for _ in range(5):
        clock.now += TICK
        backend._update()
    gd._disk_jobs.join()
    beat = json.load(open(gd.BEAT_FILE))
    assert abs(beat["at"] - time.time()) < 5 and beat["pid"] == os.getpid()


# --- the motors' own cap, a second layer under the software one -----------------------------------------------------------------


HEADS_AND_BODY = [j for j in joint_limits.MOTOR_NAME if "antenna" not in j]


def test_the_antenna_motors_keep_no_profile_of_their_own_and_the_head_motors_keep_theirs():
    backend, _ = make()
    assert all(bytes(bus(backend).regs[i][108:116]) == bytes(8) for i in (17, 18))
    assert bytes(bus(backend).regs[11][108:116]) != bytes(8)


def test_an_antenna_cap_left_in_the_motor_is_written_back_to_zero():
    """A motor keeps its cap until it loses power, so a robot deployed over the old caps must have them cleared."""
    backend, clock = awake()
    raw = bus(backend)
    raw.regs[18][108:116] = (66).to_bytes(4, "little") + (17).to_bytes(4, "little")
    for _ in range(int(12 / TICK)):                          # one motor is checked a second: nine of them in nine seconds
        clock.now += TICK
        backend._update()
        raw.advance(TICK)
    assert bytes(raw.regs[18][108:116]) == bytes(8)


def test_every_motor_gets_its_speed_cap_when_the_daemon_starts():
    backend, _ = make()
    regs = bus(backend).regs
    for joint, motor in joint_limits.MOTOR_NAME.items():
        velocity, accel = joint_limits.profile_units(joint)
        assert int.from_bytes(regs[bus(backend).ids[motor]][108:112], "little") == accel
        assert int.from_bytes(regs[bus(backend).ids[motor]][112:116], "little") == velocity
    head = int.from_bytes(regs[11][112:116], "little") * joint_limits.VELOCITY_DEG_S_PER_UNIT
    assert head == pytest.approx(joint_limits.HEAD.speed * joint_limits.PROFILE_MARGIN, rel=0.02)    # a little above the software limit
    assert head > joint_limits.HEAD.speed                                                              # never below it: the software layer shapes


@pytest.mark.parametrize("enable", [lambda b: b.c.enable_torque(), lambda b: b.c.enable_antennas(True),
                                    lambda b: b.c.enable_torque_on_ids(["stewart_1"])])
def test_the_speed_cap_is_written_before_torque_goes_on_by_any_path(enable):
    backend, _ = make()
    bus(backend).events.clear()
    for regs in bus(backend).regs.values():
        regs[108:116] = bytes(8)                            # as after a power cycle: no cap
    enable(backend)
    events = bus(backend).events
    first_torque = next(i for i, e in enumerate(events) if e.startswith("torque"))
    assert any(e.startswith("profile") for e in events[:first_torque])
    assert int.from_bytes(bus(backend).regs[11][112:116], "little") > 0


def test_a_path_that_skips_the_software_layer_is_still_held_by_the_motor():
    """The owner's concern: anything that reaches the motors without the governor (an app, a firmware default) still has the motor's own cap."""
    backend, clock = awake()
    run(backend, clock, 0.2)
    raw = bus(backend)
    raw.set_body_rotation(math.radians(150))                                  # straight to the controller, no governor
    for _ in range(100):
        raw.advance(TICK)
    cap = joint_limits.BODY.speed * joint_limits.PROFILE_MARGIN
    assert raw.worst_speed("body_yaw", since=raw.t - 2.0) <= cap * 1.05
    assert raw.worst_speed("body_yaw") <= cap * 1.05


def test_a_motor_that_lost_its_cap_is_given_it_again_and_the_log_says_so(caplog):
    backend, clock = awake()
    caplog.set_level(logging.WARNING, logger="maipai.governor")
    raw = bus(backend)
    raw.regs[11][108:116] = bytes(8)                         # a head motor lost power and forgot
    for _ in range(int(12 / TICK)):                          # one motor is checked a second: nine of them in nine seconds
        clock.now += TICK
        backend._update()
        raw.advance(TICK)
    assert int.from_bytes(raw.regs[11][112:116], "little") > 0
    assert [r.getMessage() for r in caplog.records if "stewart_1" in r.getMessage() and "speed cap" in r.getMessage()]


def test_the_log_proves_the_caps_were_written_and_read_back_from_every_motor(caplog):
    caplog.set_level(logging.INFO, logger="maipai.governor")
    backend, clock = awake()
    for _ in range(int(12 / TICK)):
        clock.now += TICK
        backend._update()
        bus(backend).advance(TICK)
    lines = [r.getMessage() for r in caplog.records]
    assert any("speed caps written to 9 motors" in m for m in lines)
    for joint in joint_limits.MOTOR_NAME:
        assert sum(1 for m in lines if f"read back from the motor of {joint}:" in m) == 1       # once each, not every second


def test_the_daemon_records_which_governor_code_it_loaded(tmp_path, monkeypatch):
    import hashlib
    record = tmp_path / "loaded"
    gd.record_loaded(str(record))
    lines = dict(line.split(" ", 1) for line in record.read_text().splitlines())
    assert lines["pid"] == str(os.getpid())
    for name in ("governed_daemon.py", "joint_limits.py"):
        assert lines[name] == hashlib.sha256((pathlib.Path(gd.__file__).parent / name).read_bytes()).hexdigest()


def _ticks(backend, clock, seconds):
    for _ in range(int(seconds / TICK)):
        clock.now += TICK
        backend._update()
        bus(backend).advance(TICK)


def test_a_failed_read_of_one_motor_is_logged_even_when_another_complaint_came_just_before(caplog):
    """2026-12-25: left_antenna had no read-back line and no error line. One shared 5 s throttle could hide the second of two complaints."""
    backend, clock = awake()
    caplog.set_level(logging.INFO, logger="maipai.governor")
    raw, real_read = bus(backend), bus(backend).async_read_raw_bytes

    def read(motor_id, addr, length):
        if motor_id in (10, 18):                            # body_rotation and left_antenna do not answer
            raise RuntimeError("Motor communication error!")
        return real_read(motor_id, addr, length)

    raw.async_read_raw_bytes = read
    _ticks(backend, clock, 12)
    lines = [r.getMessage() for r in caplog.records]
    assert any("could not check the speed cap of left_antenna" in m for m in lines)
    assert any("could not check the speed cap of body_yaw" in m for m in lines)


def test_a_motor_that_failed_to_answer_is_asked_again_at_once_and_confirmed_when_it_does(caplog):
    backend, clock = awake()
    caplog.set_level(logging.INFO, logger="maipai.governor")
    raw, real_read = bus(backend), bus(backend).async_read_raw_bytes
    fails = {"n": 2}

    def read(motor_id, addr, length):
        if motor_id == 18 and fails["n"]:
            fails["n"] -= 1
            raise RuntimeError("Motor communication error!")
        return real_read(motor_id, addr, length)

    raw.async_read_raw_bytes = read
    _ticks(backend, clock, 4.5)                             # well before the round-robin comes back to left_antenna
    lines = [r.getMessage() for r in caplog.records]
    assert any("read back from the motor of left_antenna" in m for m in lines)


def test_a_move_is_traced_per_tick_to_a_capped_file_and_a_still_robot_writes_nothing(tmp_path):
    """The trace lets one real stop give the motor's delay and lag, so the model is fitted to the robot instead of guessed."""
    trace = tmp_path / "trace.json"
    backend, clock = awake()
    run(backend, clock, 3.0)
    assert not trace.exists()                                # nothing moved: nothing stored, nothing written
    backend.want_antennas = [math.radians(100), math.radians(-100)]
    run(backend, clock, 3.0)
    run(backend, clock, 2.5)                                 # the move ends and a second of quiet passes: written once more
    gd._disk_jobs.join()
    data = json.loads(trace.read_text())
    assert data["pid"] == os.getpid() and data["joints"][-2:] == ["right_antenna", "left_antenna"]
    assert 100 < len(data["rows"]) <= gd.TRACE_ROWS
    row = data["rows"][len(data["rows"]) // 2]
    assert len(row) == 1 + 2 * len(data["joints"]) + 1
    right = data["joints"].index("right_antenna")
    assert max(r[1 + 2 * right] for r in data["rows"]) == pytest.approx(100.0, abs=1.0)      # the command reached the target
    assert max(r[2 + 2 * right] for r in data["rows"]) > 90.0                                # and the motor followed


def test_a_hold_is_marked_in_the_trace(tmp_path):
    backend, clock = awake()
    bus(backend).hand["right_antenna"] = 60.0
    bus(backend).pos["right_antenna"] = 60.0
    backend.want_antennas = [0.0, 0.0]
    run(backend, clock, 6.0)                                 # past the first periodic write
    gd._disk_jobs.join()
    data = json.loads((tmp_path / "trace.json").read_text())
    right = data["joints"].index("right_antenna")
    assert any(right in r[-1] for r in data["rows"])


def test_the_trace_keeps_only_the_last_rows():
    backend, clock = awake()
    for i in range(15):                                      # a move that goes on longer than the 30 s kept
        backend.want_antennas = [math.radians(170 * (-1) ** i), math.radians(-170 * (-1) ** i)]
        run(backend, clock, 3.0)
    assert len(backend.c.trace._rows) == gd.TRACE_ROWS


def test_a_motor_switch_from_another_thread_never_stops_the_motor_loop(monkeypatch):
    """Pollen's HTTP thread turns the motors off (a lift) while the motor loop is inside a governed step. The reset it makes cleared
    the governor's state under the loop: KeyError 'stewart_1', the loop died, and the robot being carried lost its motor loop (2026-12-25)."""
    holder = {}
    fired = []

    def measure(before, after):
        if "backend" in holder and not fired:
            fired.append(True)
            thread = threading.Thread(target=holder["backend"].disable_motors)
            thread.start()
            thread.join(0.3)                                 # without a lock the reset runs now, under the step
            holder["thread"] = thread
        return max(abs(after[n] - before[n]) for n in gd.HEAD)

    monkeypatch.setattr(gd, "head_turn", lambda: measure)
    backend, clock = awake()
    holder["backend"] = backend
    backend.want = [0.0] + [math.radians(10)] * 6
    run(backend, clock, 0.5)                                 # raises KeyError on the old code
    holder["thread"].join(2.0)
    assert fired and not holder["thread"].is_alive()
    run(backend, clock, 0.5)                                 # and the loop goes on afterwards


def test_a_goto_does_not_wait_the_full_time_for_a_motor_that_never_arrives():
    """One held or dead motor kept the governor from settling, so every goto waited the full 8 s and Pollen dropped the moves meanwhile."""
    import asyncio
    backend, clock = awake()
    bus(backend).hand["stewart_2"] = 0.0                     # stewart_2 is held where it is
    backend.want = [0.0] + [math.radians(15)] * 6

    async def go():
        task = asyncio.ensure_future(backend.goto_target())
        for _ in range(gd.SETTLE_POLLS):
            await asyncio.sleep(0)
            clock.now += TICK
            backend._update()
            bus(backend).advance(TICK)
            if task.done():
                return _
        return None

    async def fast_sleep(_):
        await real_sleep(0)
    real_sleep = asyncio.sleep
    import unittest.mock as mock
    with mock.patch.object(gd.asyncio, "sleep", fast_sleep):
        polls = asyncio.run(go())
    assert polls is not None and polls < gd.SETTLE_POLLS / 2


def test_one_motor_that_does_not_move_while_the_others_do_is_named_not_responding(caplog):
    backend, clock = awake()
    bus(backend).hand["stewart_2"] = 0.0
    backend.want = [0.0] + [math.radians(25)] * 6
    with caplog.at_level(logging.INFO, logger="maipai.governor"):
        run(backend, clock, 8.0)
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert "stewart_2 is not responding" in text and "hardware error" in text
    assert "stewart_2 is held or pushed" not in text


def test_the_caps_file_says_each_motors_state_without_the_journal(tmp_path, monkeypatch):
    """The journal dropped or hid the left_antenna line twice; this file is read with a plain cat and does not depend on log lines."""
    monkeypatch.setattr(gd, "CAPS_FILE", str(tmp_path / "caps.json"))
    backend, clock = awake()
    raw, real_read = bus(backend), bus(backend).async_read_raw_bytes

    def read(motor_id, addr, length):
        if motor_id == 18:
            raise RuntimeError("Motor communication error!")
        return real_read(motor_id, addr, length)

    raw.async_read_raw_bytes = read
    _ticks(backend, clock, 12)
    gd._disk_jobs.join()
    state = json.loads((tmp_path / "caps.json").read_text())
    assert state["pid"] == os.getpid()
    assert state["motors"]["left_antenna"] == "failed"
    assert {v for k, v in state["motors"].items() if k != "left_antenna"} == {"confirmed"} and len(state["motors"]) == 9


def test_a_motor_never_confirmed_is_named_in_the_log(caplog):
    backend, clock = awake()
    caplog.set_level(logging.INFO, logger="maipai.governor")
    raw, real_read = bus(backend), bus(backend).async_read_raw_bytes

    def read(motor_id, addr, length):
        if motor_id == 18:
            raise RuntimeError("Motor communication error!")
        return real_read(motor_id, addr, length)

    raw.async_read_raw_bytes = read
    _ticks(backend, clock, 40)
    assert [r.getMessage() for r in caplog.records if "left_antenna" in r.getMessage() and "not been confirmed" in r.getMessage()]
    assert not [r for r in caplog.records if "not been confirmed" in r.getMessage() and "right_antenna" in r.getMessage()]


def test_a_motor_that_does_not_answer_does_not_stop_the_loop(caplog):
    backend, clock = awake()

    def broken(*args):
        raise RuntimeError("Motor communication error!")

    bus(backend).async_write_raw_bytes = broken
    bus(backend).async_read_raw_bytes = broken
    for _ in range(300):
        clock.now += TICK
        backend._update()
    backend.c.enable_torque()                                # and torque still goes on; the software limit is the layer in force


def test_a_slow_disk_queues_one_trace_write_not_one_a_tick(monkeypatch):
    """F20: the trace is marked written when it is queued, so a stuck disk does not pile up jobs."""
    queued = []
    monkeypatch.setattr(gd, "_defer_disk", lambda *a: queued.append(a))
    trace = gd.MoveTrace(path="unused")
    for i in range(50):
        trace.tick(1000.0 + i * TICK, ("body_yaw",), {}, {}, (), True)
    assert len(queued) == 1


def test_a_head_motor_carrying_a_load_gets_as_far_through_the_governor_as_it_does_on_the_stock_path():
    """2026-12-29: a 10 degree lead capped head torque, so a loaded motor stopped far short of where it would get with no limiter."""
    backend, clock = awake()
    b = bus(backend)
    b.need = {"stewart_4": 20.0}
    backend.want = [0.0] + [math.radians(40.0)] * 6
    run(backend, clock, 8.0)
    assert b.pos["stewart_4"] >= 19.0                        # with no limiter it ends at 20
