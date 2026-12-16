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
