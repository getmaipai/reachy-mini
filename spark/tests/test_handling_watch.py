"""Fallen or carried: the kit turns the motors off, asks for help after a fall, and puts them back."""
import types

import handling_watch
import pytest
import kit_service


@pytest.fixture(autouse=True)
def _own_flag(tmp_path, monkeypatch):
    """The block flag is a file: keep every test off the real /tmp one."""
    monkeypatch.setattr(handling_watch, "FLAG", str(tmp_path / "handled-flag"))


def report(motors_on=True, ask=False, motion="resting", posture="upright", fast=False, holding=False, fallen=False):
    return types.SimpleNamespace(motion=motion, posture=posture, moving_fast=fast, holding=holding,
                                 fallen=fallen, motors_on=motors_on, ask_for_help=ask)


def actions():
    events = []
    acts = handling_watch.HandlingActions(
        post=lambda path, *a, **k: events.append(("post", path)),
        play=lambda name: events.append(("play", name)),
        log=lambda message: events.append(("log", message)),
    )
    return acts, events


def posts(events):
    return [value for kind, value in events if kind == "post"]


def test_carried_while_awake_turns_the_motors_off_then_wakes_it_again():
    acts, events = actions()
    acts.apply(report(), "enabled")
    acts.apply(report(motors_on=False, motion="carried", holding=True), "enabled")
    assert posts(events) == ["/api/motors/set_mode/disabled"]
    assert acts.handled is True
    acts.apply(report(motors_on=False, motion="carried", holding=True), "disabled")
    assert posts(events) == ["/api/motors/set_mode/disabled"]
    acts.apply(report(motion="put_down"), "disabled")
    assert posts(events) == ["/api/motors/set_mode/disabled", "/api/motors/set_mode/enabled",
                             "/api/move/play/wake_up"]
    assert acts.handled is False


def test_picked_up_while_asleep_never_turns_the_motors_on():
    acts, events = actions()
    acts.apply(report(motors_on=False, holding=True, motion="lifted"), "disabled")
    acts.apply(report(), "disabled")
    assert posts(events) == []


def test_a_fall_plays_the_help_call():
    acts, events = actions()
    acts.apply(report(motors_on=False, ask=True, fallen=True, posture="on_back"), "enabled")
    played = [value for kind, value in events if kind == "play"]
    assert len(played) == 1 and played[0].split("/")[-1] in handling_watch.CLIPS["help"]
    assert any(kind == "log" and value.startswith("HELP") for kind, value in events)


def test_a_failed_motor_call_says_what_to_do():
    said = []

    def post(path, *a, **k):
        raise OSError("no daemon")

    acts = handling_watch.HandlingActions(post=post, play=lambda name: None, log=said.append)
    acts.apply(report(motors_on=False, holding=True), "enabled")
    assert any("Turn the robot off" in line for line in said)


def test_head_pose_is_read_from_the_daemon_state():
    state = {"head_pose": {"roll": 0.1, "pitch": 0.5, "yaw": -0.2},
             "imu": {"accelerometer": [0, 0, 9.8], "gyroscope": [0, 0, 0], "quaternion": [1, 0, 0, 0],
                     "temperature": 40.0}}
    rpy, imu = handling_watch.parse_state(state)
    assert rpy == (0.1, 0.5, -0.2)
    assert imu["temperature_c"] == 40.0 and tuple(imu["accelerometer"]) == (0, 0, 9.8)
    assert handling_watch.parse_state({"imu": None}) == (None, None)


def test_a_held_robot_is_not_woken_or_revived(monkeypatch):
    events = []
    service = kit_service.Companion.__new__(kit_service.Companion)
    service.handling = types.SimpleNamespace(handled=True)
    service.home = None
    monkeypatch.setattr(kit_service, "log", lambda message: None)
    monkeypatch.setattr(kit_service, "post", lambda path, *a, **k: events.append(path))
    service._wake_and_chat("wake word")
    assert events == []


def plays(events):
    return [value for kind, value in events if kind == "play"]


def test_being_picked_up_says_a_carry_line_once():
    acts, events = actions()
    acts.apply(report(), "enabled")
    for _ in range(5):
        acts.apply(report(motors_on=False, motion="carried", holding=True), "enabled")
    assert len(plays(events)) == 1 and plays(events)[0] in handling_watch.CLIPS["carry"]


def test_a_second_pickup_within_the_gap_stays_quiet_and_a_later_one_speaks():
    now = [0.0]
    events = []
    acts = handling_watch.HandlingActions(post=lambda *a, **k: None, play=events.append, log=lambda m: None, clock=lambda: now[0])
    for t, holding in ((0, True), (1, False), (5, True), (6, False), (40, True)):
        now[0] = t
        acts.apply(report(motors_on=not holding, holding=holding), "disabled" if holding else "enabled")
    assert len(events) == 2


def test_the_same_line_never_plays_twice_in_a_row():
    events = []
    acts = handling_watch.HandlingActions(post=lambda *a, **k: None, play=events.append, log=lambda m: None, pick=lambda c: c[0])
    for _ in range(6):
        acts.apply(report(motors_on=False, ask=True, fallen=True), "disabled")
    assert len(events) == 6 and all(a != b for a, b in zip(events, events[1:]))
    assert len(set(events)) > 1


def test_a_fall_does_not_also_say_a_carry_line():
    acts, events = actions()
    acts.apply(report(motors_on=False, holding=True, fallen=True, ask=True), "enabled")
    assert len(plays(events)) == 1 and plays(events)[0] in handling_watch.CLIPS["help"]


def test_the_block_flag_is_up_while_held_and_down_after(tmp_path, monkeypatch):
    monkeypatch.setattr(handling_watch, "FLAG", str(tmp_path / "flag"))
    acts, _ = actions()
    acts.apply(report(), "enabled")
    assert not handling_watch.blocked()
    acts.apply(report(motors_on=False, holding=True), "enabled")
    assert handling_watch.blocked()
    acts.apply(report(), "disabled")
    assert not handling_watch.blocked()


def test_a_head_move_asked_while_blocked_queues_nothing(tmp_path, monkeypatch):
    import home_body
    monkeypatch.setattr(handling_watch, "FLAG", str(tmp_path / "flag"))
    open(handling_watch.FLAG, "w").close()
    class Boom:
        def __getattr__(self, name):
            raise AssertionError("the robot was asked to move: " + name)
    assert home_body.move_head(Boom(), Boom(), 10.0, 5.0, 1.0) == (10.0, 5.0)


def test_the_robots_own_head_move_is_not_a_hand():
    own = handling_watch.OwnMotion()
    assert not own.update({}, (0.0, 0.5, 0.0), 0.0)
    assert own.update({}, (0.0, 0.5, 0.3), 0.1)             # the head swings 0.3 rad in 0.1 s
    assert own.update({}, (0.0, 0.5, 0.3), 1.0)             # still not believed for 1.5 s after
    assert not own.update({}, (0.0, 0.5, 0.3), 2.0)
    own.update({"target_head_pose": {"pitch": 0.5, "yaw": 0.0}}, (0.0, 0.5, 0.3), 3.0)
    assert own.update({"target_head_pose": {"pitch": 0.5, "yaw": 0.2}}, (0.0, 0.5, 0.3), 3.1)   # a new target is a command


def test_a_target_the_daemon_keeps_reporting_is_not_a_move():
    """Seen on the robot: an enabled head always has a target, so the watch never believed the sensor and missed every lift."""
    own = handling_watch.OwnMotion()
    for i in range(30):          # the creep of a resting target, measured on the robot
        state = {"target_head_pose": {"roll": -0.047, "pitch": -0.55, "yaw": -0.837 - 0.0002 * i},
                 "target_head_joints": [-0.87, 0.788 + 0.0025 * i], "target_body_yaw": None}
        assert not own.update(state, (-0.023, -0.557, -0.823), i * 0.1)


def test_a_body_or_joint_command_without_a_head_pose_still_counts():
    own = handling_watch.OwnMotion()
    own.update({"target_body_yaw": 0.0}, None, 0.0)
    assert own.update({"target_body_yaw": 0.1}, None, 0.1)
    own = handling_watch.OwnMotion()
    own.update({"target_head_joints": [0.0, 0.0]}, None, 0.0)
    assert own.update({"target_head_joints": [0.0, 0.1]}, None, 0.1)


def test_a_hand_lifting_the_body_is_not_own_motion():
    own = handling_watch.OwnMotion()
    own.update({}, (0.0, 0.5, 0.0), 0.0)
    assert not own.update({}, (0.0, 0.5, 0.001), 0.1)


def test_motors_off_again_and_again_latches_the_watch_off():
    now = [0.0]
    events = []
    acts = handling_watch.HandlingActions(post=lambda path, *a, **k: events.append(path), play=lambda c: None,
                                          log=lambda m: events.append("LOG " + m), clock=lambda: now[0])
    for cycle in range(5):
        now[0] += 5
        acts.apply(report(motors_on=False, holding=True), "enabled")
        now[0] += 5
        acts.apply(report(), "disabled")
    offs = [e for e in events if e == "/api/motors/set_mode/disabled"]
    assert len(offs) == handling_watch.MAX_CYCLES
    assert any(e.startswith("LOG") and "own moves" in e for e in events)
    now[0] += handling_watch.LATCH_S + 1
    acts.apply(report(motors_on=False, holding=True), "enabled")
    assert events.count("/api/motors/set_mode/disabled") == handling_watch.MAX_CYCLES + 1


def test_no_carry_line_is_said_while_home_or_the_chat_app_is_talking_but_a_help_line_goes_to_the_speaker_owner():
    events = []
    acts = handling_watch.HandlingActions(post=lambda *a, **k: None, play=events.append, log=lambda m: None, busy=lambda: True)
    acts.apply(report(motors_on=False, ask=True, fallen=True), "enabled")
    acts.apply(report(motors_on=False, holding=True), "enabled")
    assert [e for e in events if "carry" in e] == []
    assert any("help" in e for e in events)         # speaker.py decides: it may stop Home's turn for a help line


def test_with_the_motors_off_a_swinging_head_is_a_hand_not_the_robot():
    """Seen on the robot: asleep and lifted, the limp head swung and every reading was thrown away."""
    own = handling_watch.OwnMotion()
    for i in range(20):
        state = {"control_mode": "disabled", "target_head_pose": {"pitch": -0.55, "yaw": -0.83 + 0.1 * i}}
        assert not own.update(state, (0.0, 0.5 + 0.2 * (i % 2), 0.0), i * 0.1)


def test_the_sag_right_after_the_motors_go_off_is_still_the_robots_own():
    own = handling_watch.OwnMotion()
    own.update({"control_mode": "enabled"}, (0.0, 0.1, 0.0), 0.0)
    assert own.update({"control_mode": "disabled"}, (0.0, 0.5, 0.0), 0.1)
    assert own.update({"control_mode": "disabled"}, (0.0, 0.6, 0.0), 1.0)
    assert not own.update({"control_mode": "disabled"}, (0.0, 0.9, 0.0), 1.7)


# --- a lift while the robot moves itself (2026-12-17, found on a robot: picked up several times awake, no line, it kept turning) ---

import dataclasses


@dataclasses.dataclass(frozen=True)
class Reading:
    accelerometer: tuple = (0.0, 0.0, 9.81)
    gyroscope: tuple = (0.0, 0.0, 0.0)


class Monitor:
    """Stands in for the shared detector: remembers what it was fed and answers with a set report."""

    def __init__(self):
        self.fed = []
        self.answer = report()

    def update(self, reading, now, head_rpy=None):
        self.fed.append(reading)
        return self.answer


def watch():
    acts, events = actions()
    monitor = Monitor()
    return handling_watch.Watch(monitor, acts, to_body=lambda reading, rpy, before, dt: reading, log=lambda m: events.append(("log", m))), monitor, events


def turning(i):
    """The head turning 0.1 rad every reading: the robot's own move."""
    return {"control_mode": "enabled"}, (0.0, 0.0, 0.1 * i), i * 0.1


def test_the_sensor_is_still_read_while_the_robot_turns_but_its_gyro_is_not_believed():
    w, monitor, _ = watch()
    for i in range(10):
        state, rpy, now = turning(i)
        w.step(state, Reading(gyroscope=(0.0, 0.0, 1.0)), rpy, now)
    assert len(monitor.fed) == 10                                   # before: every reading during a turn was thrown away
    assert all(r.gyroscope == (0.0, 0.0, 0.0) for r in monitor.fed[1:])
    assert not handling_watch.blocked()                             # a plain head move pauses nothing


def test_a_lift_seen_while_turning_stops_the_motors_and_says_the_line():
    w, monitor, events = watch()
    for i in range(20):
        state, rpy, now = turning(i)
        if i == 10:
            monitor.answer = report(motors_on=False, motion="lifted", holding=True)
        w.step(state, Reading(accelerometer=(0.0, 0.0, 12.5 if i >= 6 else 9.81)), rpy, now)
    assert set(posts(events)) == {"/api/motors/set_mode/disabled"}
    assert len(plays(events)) == 1 and plays(events)[0] in handling_watch.CLIPS["carry"]
    assert handling_watch.held()


def test_a_jolt_while_turning_holds_the_body_still_to_feel_for_a_hand_and_lets_go_after():
    w, _, events = watch()
    for i in range(5):
        w.step(*turning(i)[:1], Reading(), turning(i)[1], turning(i)[2])
    assert not handling_watch.blocked()
    w.step({"control_mode": "enabled"}, Reading(accelerometer=(0.0, 0.0, 11.2)), (0.0, 0.0, 0.6), 0.5)
    assert handling_watch.blocked() and not handling_watch.held()   # no new move starts, and it is not counted as a carry
    assert any(kind == "log" and "holding still" in value for kind, value in events)
    w.step({"control_mode": "enabled"}, Reading(), (0.0, 0.0, 0.6), 0.5 + handling_watch.FEEL_S + 0.1)
    assert not handling_watch.blocked()


def test_a_shaky_table_cannot_keep_it_frozen():
    w, _, events = watch()
    w.step({"control_mode": "enabled"}, Reading(), (0.0, 0.0, 0.0), 0.0)
    for i in range(1, 100):                                        # ten seconds of turning with a jolt in every reading
        w.step({"control_mode": "enabled"}, Reading(accelerometer=(0.0, 0.0, 11.2)), (0.0, 0.0, 0.1 * i), i * 0.1)
    assert sum(1 for kind, value in events if kind == "log" and "holding still" in value) == 1


def test_a_carry_line_the_speaker_had_no_room_for_is_said_when_it_is_free_and_dropped_after_a_put_down():
    taken = [True]
    events = []
    acts = handling_watch.HandlingActions(post=lambda *a, **k: None, play=events.append, log=lambda m: None, busy=lambda: taken[0])
    acts.apply(report(motors_on=False, holding=True), "enabled")
    assert events == []
    taken[0] = False
    acts.apply(report(motors_on=False, holding=True), "disabled")
    acts.apply(report(motors_on=False, holding=True), "disabled")
    assert len(events) == 1 and "carry" in events[0]
    taken[0] = True
    acts2 = handling_watch.HandlingActions(post=lambda *a, **k: None, play=events.append, log=lambda m: None, busy=lambda: taken[0])
    acts2.apply(report(motors_on=False, holding=True), "enabled")
    acts2.apply(report(), "disabled")
    taken[0] = False
    acts2.apply(report(), "enabled")
    assert len(events) == 1


def test_an_open_home_conversation_does_not_silence_the_carry_line():
    """Found on a robot: awake with Home answering, a Home session counted as a voice, so the line was never said."""
    free = types.SimpleNamespace(busy=lambda: False)
    speaking = types.SimpleNamespace(busy=lambda: True)
    home_awake = types.SimpleNamespace(home=types.SimpleNamespace(active=True), app_running=True)
    stock_app = types.SimpleNamespace(home=None, app_running=True)
    assert not kit_service.carry_line_must_wait(home_awake, free)
    assert kit_service.carry_line_must_wait(home_awake, speaking)
    assert kit_service.carry_line_must_wait(stock_app, free)


def test_the_real_detector_sees_a_brisk_lift_while_the_head_turns():
    handling = pytest.importorskip("maipai_bot_host.presence.handling")
    acts, events = actions()
    w = handling_watch.Watch(handling.HandlingMonitor(), acts, handling.to_body_frame)
    for i in range(30):
        accel = (0.0, 0.0, 12.5) if i >= 10 else (0.0, 0.0, 9.81)
        w.step({"control_mode": "enabled"}, handling.ImuReading(accelerometer=accel, gyroscope=(0.0, 0.0, 1.0),
                                                                quaternion=(1.0, 0.0, 0.0, 0.0), temperature_c=30.0),
               (0.0, 0.0, 0.1 * i), i * 0.1)
    assert "/api/motors/set_mode/disabled" in posts(events)
    assert len(plays(events)) == 1
