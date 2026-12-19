"""Talk timing step 3: the two silent cues. Notice is a glance at the speaker and back; Offer is a turn, a held head tilt, then relax."""
import math
import sys
import types

import pytest


def stub_sdk():
    """Stub the robot-only modules the motions import lazily. Returns the fake move class."""
    dance = types.ModuleType("reachy_mini_conversation_app.dance_emotion_moves")

    class GotoQueueMove:
        def __init__(self, target_head_pose=None, start_head_pose=None, target_antennas=None,
                     start_antennas=None, target_body_yaw=None, start_body_yaw=None, duration=None):
            self.target_head_pose = target_head_pose
            self.start_head_pose = start_head_pose
            self.target_antennas = target_antennas
            self.start_antennas = start_antennas
            self.target_body_yaw = target_body_yaw
            self.start_body_yaw = start_body_yaw
            self.duration = duration

    dance.GotoQueueMove = GotoQueueMove
    utils = types.ModuleType("reachy_mini.utils")

    def create_head_pose(x=0, y=0, z=0, roll=0, pitch=0, yaw=0, degrees=False):
        return (x, y, z, roll, pitch, yaw)

    utils.create_head_pose = create_head_pose
    app = sys.modules.setdefault("reachy_mini_conversation_app", types.ModuleType("reachy_mini_conversation_app"))
    mini = sys.modules.setdefault("reachy_mini", types.ModuleType("reachy_mini"))
    sys.modules["reachy_mini_conversation_app.dance_emotion_moves"] = dance
    sys.modules["reachy_mini.utils"] = utils
    app.dance_emotion_moves = dance
    mini.utils = utils
    return GotoQueueMove


class FakeRobot:
    def __init__(self, body_deg=0.0):
        import numpy
        self.body_deg = body_deg
        yaw = math.radians(body_deg)
        self.pose = numpy.array([[math.cos(yaw), -math.sin(yaw), 0, 0], [math.sin(yaw), math.cos(yaw), 0, 0], [0, 0, 1, 0], [0, 0, 0, 1.0]])

    def get_current_head_pose(self):
        return self.pose

    def get_current_joint_positions(self):
        return ((math.radians(self.body_deg), 0.0, 0.0), ("antenna-0", "antenna-1"))


class RecordingManager:
    def __init__(self):
        self.moves = []
        self.cleared = 0

    def queue_move(self, move):
        self.moves.append(move)

    def clear_move_queue(self):
        self.cleared += 1
        self.moves_at_clear = len(self.moves)


AIM = (0.0, -10.0)


# ---------------------------------------------------------------- bearing


def test_a_bearing_from_home_becomes_a_head_yaw_in_degrees():
    import home_gestures

    assert home_gestures.bearing_yaw_deg(math.pi / 2) == pytest.approx(0.0)
    assert home_gestures.bearing_yaw_deg(math.pi / 4) == pytest.approx(45.0)
    assert home_gestures.bearing_yaw_deg(3 * math.pi / 4) == pytest.approx(-45.0)
    assert home_gestures.bearing_yaw_deg(-math.pi) == pytest.approx(-90.0)       # 270 degrees wraps to -90
    assert home_gestures.bearing_yaw_deg(-math.pi / 2) == pytest.approx(__import__('motion_gate').YAW_LIMIT_DEG)   # 180 is held to the yaw limit


def test_a_missing_or_broken_bearing_is_none():
    import home_gestures

    for bad in (None, float("nan"), float("inf"), "left", True):
        assert home_gestures.bearing_yaw_deg(bad) is None


# ---------------------------------------------------------------- notice


def test_notice_glances_at_the_speaker_for_a_second_and_goes_back():
    import home_body
    import home_gestures

    runner = home_gestures.CueRunner()
    assert runner.active() is False
    assert runner.start("notice", 40.0, AIM, 100.0) is None
    assert runner.active() is True
    assert runner.due(100.0) == [("head", 40.0, -10.0, 0.0, 0.4)]
    assert runner.due(101.39) == []                                  # still holding the glance
    assert runner.due(101.41) == [("turn", 0.0, -10.0, 0.4)]         # back to where it was looking
    assert runner.active() is False
    assert runner.busy_until == pytest.approx(101.4 + 2 * 0.4 + home_body.MOVE_SETTLE_S)


def test_a_far_glance_takes_longer_to_get_there():
    import home_gestures

    runner = home_gestures.CueRunner()
    runner.start("notice", 120.0, AIM, 100.0)
    assert runner.due(100.0) == [("head", 120.0, -10.0, 0.0, 1.0)]   # 120 degrees at 120 degrees a second


def test_notice_needs_somewhere_to_look():
    import home_gestures

    runner = home_gestures.CueRunner()
    assert runner.start("notice", None, AIM, 100.0) == "no bearing"
    assert runner.start("notice", 5.0, AIM, 100.0) == "already looking"
    assert runner.active() is False


# ---------------------------------------------------------------- offer


def test_offer_turns_tilts_holds_two_seconds_and_relaxes():
    import home_body
    import home_gestures

    runner = home_gestures.CueRunner()
    assert runner.start("offer", 90.0, AIM, 100.0) is None
    assert runner.due(100.0) == [("turn", 90.0, -10.0, 1.0)]
    assert runner.due(101.09) == []
    assert runner.due(101.11) == [("head", 90.0, -10.0, home_gestures.OFFER_TILT_DEG, 0.4)]
    assert runner.active() is True
    assert runner.due(103.49) == []                                  # tilt held: 0.4 s to get there, then 2.0 s
    assert runner.due(103.51) == [("turn", 0.0, -10.0, 1.0)]         # nobody took it: level the head and look away
    assert runner.active() is False
    assert runner.busy_until == pytest.approx(103.5 + 2 * 1.0 + home_body.MOVE_SETTLE_S)
    assert home_gestures.OFFER_HOLD_S == 2.0
    assert 0 < home_gestures.OFFER_TILT_DEG <= home_gestures.ROLL_LIMIT_DEG


def test_offer_at_someone_already_faced_only_tilts():
    import home_gestures

    for bearing in (1.0, None):
        runner = home_gestures.CueRunner()
        assert runner.start("offer", bearing, AIM, 100.0) is None
        assert runner.due(100.0) == [("head", 0.0, -10.0, home_gestures.OFFER_TILT_DEG, 0.4)]
        assert runner.due(102.39) == []
        assert runner.due(102.41) == [("turn", 0.0, -10.0, 0.6)]
        assert runner.active() is False


def test_relax_levels_the_head_and_stays_on_the_person():
    import home_gestures

    runner = home_gestures.CueRunner()
    runner.start("offer", 90.0, AIM, 100.0)
    runner.due(100.0)
    runner.due(101.11)
    assert runner.start("relax", None, (90.0, -10.0), 101.5) is None
    assert runner.due(101.5) == [("turn", 90.0, -10.0, 0.5)]
    assert runner.active() is False
    assert runner.due(110.0) == []                                   # the look away was dropped


def test_relax_with_no_offer_does_nothing():
    import home_gestures

    runner = home_gestures.CueRunner()
    assert runner.start("relax", None, AIM, 100.0) == "nothing to relax"
    runner.start("notice", 40.0, AIM, 100.0)
    assert runner.start("relax", None, AIM, 100.2) == "nothing to relax"
    assert runner.due(100.2) == [("head", 40.0, -10.0, 0.0, 0.4)]    # the glance goes on


# ---------------------------------------------------------------- when not to


def test_a_blocked_cue_does_not_start():
    import home_gestures

    runner = home_gestures.CueRunner()
    for reason in ("speaking", "looking around", "searching"):
        assert runner.start("offer", 90.0, AIM, 100.0, blocked=reason) == reason
        assert runner.start("notice", 40.0, AIM, 100.0, blocked=reason) == reason
    assert runner.active() is False
    assert runner.due(200.0) == []


def test_one_cue_at_a_time_and_a_gap_between_them():
    import home_gestures

    runner = home_gestures.CueRunner()
    runner.start("notice", 40.0, AIM, 100.0)
    assert runner.start("offer", 90.0, AIM, 100.2) == "busy"
    runner.due(101.41)
    assert runner.active() is False
    assert runner.start("notice", 40.0, AIM, 100.0 + home_gestures.CUE_GAP_S - 0.1) == "too soon"
    assert runner.start("notice", 40.0, AIM, 100.0 + home_gestures.CUE_GAP_S) is None


def test_an_unknown_cue_is_refused():
    import home_gestures

    assert home_gestures.CUES == ("notice", "offer", "relax")
    assert home_gestures.CueRunner().start("wave", 40.0, AIM, 100.0) == "unknown cue"


def test_cancel_drops_everything_left():
    import home_gestures

    runner = home_gestures.CueRunner()
    runner.start("offer", 90.0, AIM, 100.0)
    runner.due(100.0)
    runner.cancel()
    assert runner.active() is False
    assert runner.due(200.0) == []


# ---------------------------------------------------------------- moving the robot


def test_a_head_step_moves_only_the_head_inside_the_limits_and_holds():
    stub_sdk()
    import home_body
    import home_gestures

    robot, manager = FakeRobot(body_deg=0.0), RecordingManager()
    aim = home_gestures.perform(("head", 80.0, -40.0, 30.0, 0.4), robot, manager)
    assert aim == (50.0, -30.0)                                      # neck limit from the body, and the pitch limit
    assert manager.cleared == 1 and manager.moves_at_clear == 0      # the queue is cleared before anything is queued
    go, hold = manager.moves
    assert go.start_head_pose is robot.pose
    assert go.target_head_pose == (0, 0, 0, home_gestures.ROLL_LIMIT_DEG, -30.0, 50.0)
    assert go.duration == pytest.approx(home_body.humane_move.glide_seconds(50.0))    # 0.4 s was asked: stretched so the peak stays under the daemon's limit
    assert go.start_body_yaw == go.target_body_yaw == pytest.approx(0.0)    # the body does not move
    assert go.start_antennas == go.target_antennas == ("antenna-0", "antenna-1")
    assert hold.start_head_pose == hold.target_head_pose == go.target_head_pose
    assert hold.duration == float("inf")
    assert hold.start_body_yaw == hold.target_body_yaw == pytest.approx(0.0)


def test_a_head_step_never_passes_the_yaw_limit():
    stub_sdk()
    import home_body
    import home_gestures

    robot, manager = FakeRobot(body_deg=120.0), RecordingManager()
    assert home_gestures.perform(("head", 175.0, 40.0, -30.0, 0.4), robot, manager) == (home_body.YAW_LIMIT_DEG, 25.0)
    assert manager.moves[0].target_head_pose == (0, 0, 0, -home_gestures.ROLL_LIMIT_DEG, 25.0, home_body.YAW_LIMIT_DEG)
    assert manager.moves[0].target_body_yaw == pytest.approx(math.radians(120.0))


def test_a_turn_step_goes_through_the_body_helper_move(monkeypatch):
    stub_sdk()
    import home_body
    import home_gestures

    calls = []

    def move_head(robot, manager, yaw, pitch, duration, **_kwargs):
        calls.append((robot, manager, yaw, pitch, duration))
        return (yaw, pitch)

    monkeypatch.setattr(home_body, "move_head", move_head)
    robot, manager = FakeRobot(), RecordingManager()
    assert home_gestures.perform(("turn", 90.0, -10.0, 1.0), robot, manager) == (90.0, -10.0)
    assert calls == [(robot, manager, 90.0, -10.0, 1.0)]
    assert manager.moves == []


def test_the_module_plays_no_sound_and_opens_no_network():
    import pathlib

    import home_gestures

    source = pathlib.Path(home_gestures.__file__).read_text()
    for banned in ("play_sound", "urllib", "aplay", "socket", "subprocess"):
        assert banned not in source
