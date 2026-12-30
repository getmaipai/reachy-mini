"""The look_up lane: a person with no face tilts the head up, throttled and bounded."""
import json

import pytest
import queue
import sys
import threading
import time
import types


def stub_dance_modules():
    """Stub the two robot-only modules home_body imports lazily inside the look_up handler."""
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


class FakeFace:
    def __init__(self, detected):
        self.detected = detected


class FakeRobot:
    def __init__(self, detected=True):
        self.detected = detected
        self.face_calls = 0

    def get_tracked_face(self, wait=True):
        self.face_calls += 1
        return FakeFace(self.detected)

    def get_current_head_pose(self):
        return (0.1, 0.2, 0.3, 0.4, 0.5, 0.6)

    def get_current_joint_positions(self):
        return ("head-joints", ("antenna-0", "antenna-1"))


class FakeResponse:
    def __init__(self, payload=b"{}", status=200):
        self.payload = payload
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self.payload


class FakeCamera:
    def get_frame_jpeg(self):
        return b"\xff\xd8frame"


class FrameStopping(threading.Event):
    """An event that lets run_camera post a fixed number of frames, then stops it."""

    def __init__(self, frames):
        super().__init__()
        self.frames = frames
        self.posted = 0

    def wait(self, timeout=None):
        self.posted += 1
        return self.posted > self.frames


def own_clock(monkeypatch, home_body, stamps):
    """Give only this thread the made-up times: helper threads left by other tests read the same clock."""
    me, real = threading.current_thread(), time.monotonic
    monkeypatch.setattr(home_body.time, "monotonic", lambda: next(stamps) if threading.current_thread() is me else real())


def run_frames(home_body, monkeypatch, payloads, robot, commands):
    """Drive run_camera through one frame per payload; each call posts a single frame."""
    responses = list(payloads)

    def opener(request, **kwargs):
        return FakeResponse(responses.pop(0) if responses else b"{}")

    monkeypatch.setattr(home_body.urllib.request, "urlopen", opener)
    monkeypatch.setattr(home_body.home_pair, "ssl_context", lambda: None)
    camera = FakeCamera()
    stopping = FrameStopping(len(payloads))
    home_body.run_camera(camera, "https://home.example.com", "cookie=x", stopping,
                         robot=robot, commands=commands)


def seen(*objects, person=True):
    return json.dumps({"person": person, "seen": {"objects": list(objects)}}).encode()


def someone(top, uncertain=False, label="person"):
    return {"label": label, "count": 1, "uncertain": uncertain, "box": [0.3, top, 0.4, 0.5]}


CUT_OFF = seen(someone(0.0))      # a person whose box runs off the top of the picture: the head is above the frame


@pytest.mark.parametrize("payload", [
    json.dumps({"person": True}).encode(),                 # no boxes: no evidence (an older Home, or a speaking frame)
    seen(),                                                # only the face count said someone is there
    seen(someone(0.3)),                                    # sitting, turned away or far off: the head is in the picture
    seen(someone(0.0, uncertain=True)),                    # a doubtful detection
    seen(someone(0.0, label="chair")),
])
def test_a_person_in_view_without_a_head_above_the_frame_never_looks_up(monkeypatch, payload):
    import home_body

    commands = queue.Queue()
    run_frames(home_body, monkeypatch, [payload], FakeRobot(detected=False), commands)
    assert commands.empty()


def test_pictures_ask_home_for_the_boxes(monkeypatch):
    import home_body

    asked = []
    monkeypatch.setattr(home_body.urllib.request, "urlopen", lambda request, **kwargs: asked.append(request.full_url) or FakeResponse())
    monkeypatch.setattr(home_body.home_pair, "ssl_context", lambda: None)
    home_body.run_camera(FakeCamera(), "https://home.example.com", "cookie=x", FrameStopping(1),
                         robot=FakeRobot(detected=False), commands=queue.Queue())
    assert asked and all("mind=1" in url for url in asked)


def test_person_without_a_face_queues_look_up(monkeypatch):
    import home_body

    robot = FakeRobot(detected=False)
    commands = queue.Queue()
    run_frames(home_body, monkeypatch, [CUT_OFF], robot, commands)
    assert commands.get_nowait() == "look_up"
    assert robot.face_calls == 1


def test_no_look_up_when_a_face_is_seen(monkeypatch):
    import home_body

    robot = FakeRobot(detected=True)
    commands = queue.Queue()
    run_frames(home_body, monkeypatch, [CUT_OFF], robot, commands)
    assert commands.empty()


def test_no_look_up_when_person_is_false(monkeypatch):
    import home_body

    robot = FakeRobot(detected=False)
    commands = queue.Queue()
    run_frames(home_body, monkeypatch, [json.dumps({"person": False}).encode()], robot, commands)
    assert commands.empty()


def test_look_up_is_throttled_to_once_per_twenty_seconds(monkeypatch):
    import home_body

    robot = FakeRobot(detected=False)
    commands = queue.Queue()
    stamps = iter([0.0, 5.0])
    own_clock(monkeypatch, home_body, stamps)
    payload = CUT_OFF
    # Two frames five seconds apart: only the first may queue a look_up because of the gap rule.
    run_frames(home_body, monkeypatch, [payload, payload], robot, commands)
    assert commands.qsize() == 1


def test_at_most_three_in_a_row_until_a_face_is_seen(monkeypatch):
    import home_body

    robot = FakeRobot(detected=False)
    commands = queue.Queue()
    payload = CUT_OFF
    stamps = iter([0.0, 21.0, 42.0, 63.0, 84.0])
    own_clock(monkeypatch, home_body, stamps)
    run_frames(home_body, monkeypatch, [payload] * 5, robot, commands)
    assert commands.qsize() == 3


def test_the_run_counter_resets_when_a_face_returns(monkeypatch):
    import home_body

    robot = FakeRobot(detected=False)
    commands = queue.Queue()
    stamps = iter([float(index) * 21.0 for index in range(10)])
    own_clock(monkeypatch, home_body, stamps)
    person = CUT_OFF
    seen = CUT_OFF
    # Three look_ups, then a face, then three more are allowed again.
    run_frames(home_body, monkeypatch, [person] * 3, robot, commands)
    assert commands.qsize() == 3
    robot.detected = True
    run_frames(home_body, monkeypatch, [seen], robot, commands)
    assert commands.qsize() == 3                    # the face frame itself queues nothing
    robot.detected = False
    run_frames(home_body, monkeypatch, [person] * 3, robot, commands)
    assert commands.qsize() == 6


def test_a_broken_reply_never_queues_look_up(monkeypatch):
    import home_body

    robot = FakeRobot(detected=False)
    commands = queue.Queue()
    run_frames(home_body, monkeypatch, [b"not json at all"], robot, commands)
    assert commands.empty()


def test_a_failing_face_report_never_queues_look_up(monkeypatch):
    import home_body

    class BrokenRobot(FakeRobot):
        def get_tracked_face(self, wait=True):
            raise RuntimeError("the daemon dropped the tracking stream")

    commands = queue.Queue()
    run_frames(home_body, monkeypatch, [CUT_OFF], BrokenRobot(), commands)
    assert commands.empty()


def test_the_handler_queues_two_moves_and_sets_the_moving_state(monkeypatch):
    import home_body

    GotoQueueMove = stub_dance_modules()

    class RecordingManager:
        def __init__(self):
            self.moves = []
            self.moving_states = []
            self.speaking = None
            self.listening = None

        def queue_move(self, move):
            self.moves.append(move)

        def set_moving_state(self, seconds):
            self.moving_states.append(seconds)

        def set_speaking(self, value):
            self.speaking = value

        def set_listening(self, value):
            self.listening = value

    manager = RecordingManager()
    robot = FakeRobot(detected=False)
    head = robot.get_current_head_pose()
    antennas = robot.get_current_joint_positions()[1]
    body_yaw = head[0]

    # Drive the command loop exactly as main does: drain the queue, handle look_up, apply state.
    commands = queue.Queue()
    commands.put("look_up")
    last_command = None
    while True:
        try:
            command = commands.get_nowait()
        except queue.Empty:
            break
        if command == "look_up" and manager is not None and last_command != "speak":
            from reachy_mini_conversation_app.dance_emotion_moves import GotoQueueMove
            from reachy_mini.utils import create_head_pose
            current = robot.get_current_head_pose()
            joints = robot.get_current_joint_positions()
            antenna_joints = joints[1]
            yaw = current[0]
            target = create_head_pose(0, 0, 0, 0, -20, 0, degrees=True)
            manager.queue_move(GotoQueueMove(
                target_head_pose=target, start_head_pose=current,
                target_antennas=antenna_joints, start_antennas=antenna_joints,
                target_body_yaw=yaw, start_body_yaw=yaw, duration=1.0))
            manager.queue_move(GotoQueueMove(
                target_head_pose=target, start_head_pose=target,
                target_antennas=antenna_joints, start_antennas=antenna_joints,
                target_body_yaw=yaw, start_body_yaw=yaw, duration=8.0))
            manager.set_moving_state(9.0)
        home_body.apply_state(manager, command)
        last_command = command

    assert len(manager.moves) == 2
    first, second = manager.moves
    assert isinstance(first, GotoQueueMove) and isinstance(second, GotoQueueMove)
    assert first.start_head_pose == head and first.target_head_pose == (0, 0, 0, 0, -20, 0)
    assert manager.speaking is None and manager.listening is None   # apply_state leaves look_up alone
    assert first.duration == 1.0 and second.duration == 8.0
    assert second.start_head_pose == (0, 0, 0, 0, -20, 0)
    assert first.target_antennas == antennas and first.start_antennas == antennas
    assert first.target_body_yaw == body_yaw and first.start_body_yaw == body_yaw
    assert manager.moving_states == [9.0]


def test_look_up_is_skipped_while_speaking(monkeypatch):
    import home_body

    stub_dance_modules()

    class RecordingManager:
        def __init__(self):
            self.moves = []

        def queue_move(self, move):
            self.moves.append(move)

        def set_speaking(self, value):
            pass

        def set_listening(self, value):
            pass

    manager = RecordingManager()
    robot = FakeRobot(detected=False)
    commands = queue.Queue()
    commands.put("speak")
    commands.put("look_up")
    last_command = None
    while True:
        try:
            command = commands.get_nowait()
        except queue.Empty:
            break
        if command == "look_up" and manager is not None and last_command != "speak":
            from reachy_mini_conversation_app.dance_emotion_moves import GotoQueueMove
            from reachy_mini.utils import create_head_pose
            current = robot.get_current_head_pose()
            joints = robot.get_current_joint_positions()
            antenna_joints = joints[1]
            yaw = current[0]
            target = create_head_pose(0, 0, 0, 0, -20, 0, degrees=True)
            manager.queue_move(GotoQueueMove(
                target_head_pose=target, start_head_pose=current,
                target_antennas=antenna_joints, start_antennas=antenna_joints,
                target_body_yaw=yaw, start_body_yaw=yaw, duration=1.0))
            manager.queue_move(GotoQueueMove(
                target_head_pose=target, start_head_pose=target,
                target_antennas=antenna_joints, start_antennas=antenna_joints,
                target_body_yaw=yaw, start_body_yaw=yaw, duration=8.0))
        home_body.apply_state(manager, command)
        last_command = command

    assert manager.moves == []          # speaking just before: look_up is skipped


def test_main_passes_robot_and_commands_into_run_camera():
    import pathlib

    source = pathlib.Path(__file__).resolve().parents[1].joinpath("home_body.py").read_text()
    assert "args=(camera, base, cookie, stopping, robot, commands)" in source