"""The turn_to lane: the head settles on the person who just spoke, on both client and body."""
import asyncio
import json
import math
import os
import pathlib
import queue
import sys
import threading
import time
import types

import numpy as np
import pytest


def stub_dance_modules():
    """Stub the robot-only modules home_body imports lazily inside its handlers."""
    dance = types.ModuleType("reachy_mini_conversation_app.dance_emotion_moves")

    class GotoQueueMove:
        def __init__(self, target_head_pose=None, start_head_pose=None, target_antennas=None,
                     start_antennas=None, target_body_yaw=None, start_body_yaw=None, duration=None):
            self.target_head_pose = target_head_pose
            self.start_head_pose = start_head_pose
            self.target_antennas = target_antennas
            self.start_antennas = start_antennas
            self.target_body_yaw = body_yaw_safe(target_body_yaw)
            self.start_body_yaw = body_yaw_safe(start_body_yaw)
            self.duration = duration

    def body_yaw_safe(value):
        return value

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


# ---------------------------------------------------------------- client side


def test_head_target_deg_needs_speech_and_data():
    import home_client

    assert home_client.head_target_deg({"angle": 0.0, "speech_detected": False},
                                       {"head_pose": {"yaw": 0.0}}) is None
    assert home_client.head_target_deg({"angle": 0.0, "speech_detected": True}, {}) is None
    assert home_client.head_target_deg({"speech_detected": True}, {"head_pose": {"yaw": 0.0}}) is None


def test_head_target_deg_points_at_the_speaker_and_clamps():
    import home_client

    # Head straight ahead, source at pi/4 left of front: beta = pi/2 - pi/4 = pi/4 -> +45 degrees.
    assert home_client.head_target_deg({"angle": math.pi / 4, "speech_detected": True},
                                       {"head_pose": {"yaw": 0.0}}) == pytest.approx(45.0)
    # The head yaw shifts the target with it.
    assert home_client.head_target_deg({"angle": math.pi / 2, "speech_detected": True},
                                       {"head_pose": {"yaw": 0.3}}) == pytest.approx(math.degrees(0.3))
    # A source far to one side reaches nearly 90 degrees; the body does the part the head cannot.
    near = math.radians(4)          # just inside the ends of the sensor's range, which are not directions
    assert home_client.head_target_deg({"angle": near, "speech_detected": True},
                                       {"head_pose": {"yaw": 0.0}}) == pytest.approx(86.0)
    assert home_client.head_target_deg({"angle": math.pi - near, "speech_detected": True},
                                       {"head_pose": {"yaw": 0.0}}) == pytest.approx(-86.0)
    # Past the body's reach it clamps.
    assert home_client.head_target_deg({"angle": near, "speech_detected": True},
                                       {"head_pose": {"yaw": 2.5}}) == pytest.approx(170.0)


def test_stable_target_needs_two_agreeing_fresh_readings():
    import home_client

    now = 100.0
    assert home_client.stable_target([], now) is None
    assert home_client.stable_target([(now, 10.0)], now) is None
    assert home_client.stable_target([(now, 10.0), (now, 80.0)], now) is None
    # Readings older than the window do not count.
    stale = [(now - home_client.TURN_WINDOW_S - 1.0, float(index)) for index in range(5)]
    assert home_client.stable_target(stale, now) is None
    fresh = [(now - 0.1 * index, float(index)) for index in range(4)]
    assert home_client.stable_target(fresh, now) == pytest.approx(1.5)


def test_stable_target_needs_three_readings_near_the_median():
    import home_client

    now = 100.0
    # One tight cluster and two far outliers: only two readings sit near the median, so no turn.
    samples = [(now, 0.0), (now, 1.0), (now, 50.0), (now, 60.0)]
    assert home_client.stable_target(samples, now) is None
    samples = [(now, 0.0), (now, 1.0), (now, 2.0), (now, 50.0)]
    assert home_client.stable_target(samples, now) == pytest.approx(1.0)        # the median of the winning group


def test_direction_polling_keeps_samples_only_while_the_player_is_drained(monkeypatch):
    import home_client

    state = {home_client.DOA_URL: {"angle": math.pi / 4, "speech_detected": True},
             home_client.FULL_STATE_URL: {"head_pose": {"yaw": 0.0}}}
    monkeypatch.setattr(home_client, "_get_json", lambda url: state[url])
    monkeypatch.setattr(home_client, "DOA_POLL_S", 0.001)

    class Socket:
        async def send(self, message):
            pass

    async def until(check):
        deadline = time.monotonic() + 30
        while not check() and time.monotonic() < deadline:
            await asyncio.sleep(0.001)
        assert check()

    async def check():
        voice = home_client.HomeVoice.__new__(home_client.HomeVoice)
        voice.body = home_client.BodyFeatures(enabled=False)
        voice.body.turn_early = lambda now: None        # this test is about what gets collected
        polls, on_poll = [], voice.body.on_poll
        voice.body.on_poll = lambda *args, **kwargs: (on_poll(*args, **kwargs), polls.append(1))
        now = [100.0]
        player = home_client.Player(clock=lambda: now[0])
        task = asyncio.create_task(voice._direction(Socket(), player))
        await until(lambda: len(voice.body.turn_samples) >= 3)      # samples pile up while nothing plays
        chunk = np.zeros(home_client.FRAMES, dtype="<i2")
        player.start(1)
        player.push(np.zeros(home_client.FRAMES * 4, dtype="<i2").tobytes())
        assert player.take() is not None               # one block goes to the sound card
        player.wrote(chunk)                            # audio is ahead, and stays so while the clock stands still
        assert player.ahead_s() > 0
        frozen, seen = len(voice.body.turn_samples), len(polls)
        await until(lambda: len(polls) >= seen + 3)    # the poller runs, but stays quiet while audio leads
        assert len(voice.body.turn_samples) == frozen  # no new samples while playing
        now[0] += 1.0                                  # the player drains
        assert player.ahead_s() <= 0
        await until(lambda: len(voice.body.turn_samples) > frozen)  # and the samples come back
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    asyncio.run(check())


class FakeProc:
    def __init__(self):
        self.stdin_lines = []
        self.returncode = None
        outer = self

        class Sink:
            def write(self, text):
                outer.stdin_lines.append(text)

            def flush(self):
                pass

        self.stdin = Sink()

    def poll(self):
        return self.returncode


def test_thinking_state_sends_turn_to_before_the_state_command(monkeypatch):
    import home_client

    stamps = iter([time.monotonic()] * 10)
    monkeypatch.setattr(home_client.time, "monotonic", lambda: next(stamps))
    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    now = time.monotonic()
    for offset, target in ((0.1, 10.0), (0.2, 12.0), (0.3, 11.0)):
        body.note_direction(now - offset, target)
    body.state("thinking")
    lines = [json.loads(line) for line in body.lines.queue if '"scan"' not in line]
    assert lines[0] == {"command": "turn_to", "yaw": pytest.approx(11.0)}
    assert lines[1] == {"command": "thinking"}
    assert body.turn_samples == []                      # the turn consumed the readings


def test_answering_a_person_sixty_degrees_away_sends_a_locked_turn():
    import home_client

    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    body._last_lock_target = 0.0
    now = time.monotonic()
    for offset in (0.1, 0.2, 0.3):
        body.note_direction(now - offset, 60.0)
    body.state("thinking", now)
    body.state("speaking", now + 0.1)
    lines = [json.loads(line) for line in body.lines.queue if '"scan"' not in line]
    locked_turns = [line for line in lines if line.get("lock") is True]
    assert len(locked_turns) == 1 and locked_turns[0]["yaw"] == pytest.approx(60.0)


def test_sleep_clears_speaking_lock_for_new_body_process():
    import home_client

    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    body.proc.terminate = body.proc.kill = lambda: None
    body.proc.wait = lambda timeout=None: 0
    body._last_lock_target = 40.0
    body._heard_target = 40.0
    body.sleep()
    assert body._last_lock_target is None
    assert body._heard_target is None

    # A new helper process belongs to a new conversation. Its first speaker bearing must lock,
    # even when it is close to the previous conversation's direction.
    body.proc = FakeProc()
    body._heard_target = 42.0
    body.state("speaking")
    lines = [json.loads(line) for line in body.lines.queue if line]   # None ends the old helper's queue
    locked_turns = [line for line in lines if line.get("lock") is True]
    assert len(locked_turns) == 1 and locked_turns[0]["yaw"] == pytest.approx(42.0)


def test_thinking_turn_never_locks():
    import home_client

    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    now = time.monotonic()
    for offset in (0.1, 0.2, 0.3):
        body.note_direction(now - offset, 20.0)
    body.state("thinking", now)
    turn = next(json.loads(line) for line in body.lines.queue if '"turn_to"' in line)
    assert "lock" not in turn


def test_thinking_state_without_enough_readings_sends_no_turn(monkeypatch):
    import home_client

    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    body.note_direction(time.monotonic(), 5.0)
    body.note_direction(time.monotonic(), 90.0)                  # two readings that disagree: no turn
    body.state("thinking")
    lines = [json.loads(line) for line in body.lines.queue]
    lines = [line for line in lines if line["command"] != "listen_off"]       # the listening pose ends too; not this test's business
    assert lines == [{"command": "scan"}, {"command": "thinking"}]      # no turn; the voice is looked for instead


# ---------------------------------------------------------------- body side


class FakeClient:
    def __init__(self):
        self.commands = []

    def send_command(self, command):
        self.commands.append(command)

    def disconnect(self):
        pass


class FakeRobot:
    def stop_head_tracking(self):
        self.weights = getattr(self, "weights", []) + ["off"]

    def start_head_tracking(self, weight=1.0):
        self.__dict__.setdefault("weights", []).append(weight)

    def __init__(self, yaw_deg):
        self.client = FakeClient()
        self.media = None
        self.yaw_deg = yaw_deg

    def get_tracked_face(self, wait=True):
        class Face:
            detected = True
        return Face()

    def get_current_head_pose(self):
        yaw = math.radians(self.yaw_deg)
        return ((math.cos(yaw), -math.sin(yaw), 0.0),
                (math.sin(yaw), math.cos(yaw), 0.0),
                (0.0, 0.0, 1.0))

    def get_current_joint_positions(self):
        return ((0.0, 0.0, 0.0), (0.1, -0.1))


class FakeWobbler:
    def __init__(self, sender, sample_rate=16000):
        self.sender = sender

    def start(self):
        pass

    def stop(self):
        pass

    def feed(self, samples, play_at_ns):
        pass

    def close(self):
        pass


class RecordingManager:
    def __init__(self, current_robot=None):
        self.robot = current_robot
        self.moves = []
        self.tracking = []
        self.speaking = None
        self.listening = None
        self.moving_states = []

    def start(self):
        pass

    def stop(self, reset_to_neutral=False):
        pass

    def queue_move(self, move):
        self.moves.append(move)

    def clear_move_queue(self):
        self.cleared = getattr(self, "cleared", 0) + 1

    def set_head_tracking(self, value):
        self.tracking.append(value)

    def set_moving_state(self, seconds):
        self.moving_states.append(seconds)

    def set_speaking(self, value):
        self.speaking = value

    def set_listening(self, value):
        self.listening = value


def stub_body_modules(monkeypatch, robot, holder):
    """Install the fake SDK modules and environment home_body.main needs."""
    GotoQueueMove = stub_dance_modules()
    mini = sys.modules["reachy_mini"]
    mini.ReachyMini = lambda **kwargs: robot

    daemon = types.ModuleType("reachy_mini.daemon.commands")

    class SetSpeechOffsetsCmd:
        def __init__(self, offsets=None):
            self.offsets = offsets

    class SetWobblingCmd:
        def __init__(self, enabled=True):
            self.enabled = enabled

    daemon.SetSpeechOffsetsCmd = SetSpeechOffsetsCmd
    daemon.SetWobblingCmd = SetWobblingCmd
    sys.modules["reachy_mini.daemon.commands"] = daemon
    mini.daemon = types.ModuleType("reachy_mini.daemon")
    mini.daemon.commands = daemon

    motion = types.ModuleType("reachy_mini.motion.head_wobbler")
    motion.HeadWobbler = FakeWobbler
    sys.modules["reachy_mini.motion.head_wobbler"] = motion
    mini.motion = types.ModuleType("reachy_mini.motion")
    mini.motion.head_wobbler = motion

    app = sys.modules["reachy_mini_conversation_app"]
    moves = types.ModuleType("reachy_mini_conversation_app.moves")

    def factory(current_robot=None):
        manager = RecordingManager(current_robot=current_robot)
        holder["manager"] = manager
        return manager

    moves.MovementManager = factory
    sys.modules["reachy_mini_conversation_app.moves"] = moves
    app.moves = moves

    monkeypatch.setenv("AGENT_HOME_URL", "http://192.0.2.20:8787")
    monkeypatch.setenv("AGENT_HOME_COOKIE", "session=fake")
    holder["manager"] = None
    return GotoQueueMove


class FakeStdin:
    """Yields the queued lines; between them it waits briefly for more, like an idle pipe."""

    def __init__(self, lines):
        self.lines = list(lines)
        self._pause = threading.Event()         # never set: wait() on it is a pause no test can patch away

    def readline(self):
        deadline = time.monotonic() + 30
        while not self.lines and time.monotonic() < deadline:
            # Not time.sleep: a helper left running by an earlier test spun here while a later test stood time.sleep in
            # with list.append and froze the clock, and the list grew past 4 GB (run_guard, 2026-12-22).
            self._pause.wait(0.005)
        if self.lines:
            return self.lines.pop(0)
        return ""


def run_main(monkeypatch, stdin_lines, holder):
    """Run home_body.main in a thread with fakes; returns the recording manager once queued."""
    import home_body

    robot = FakeRobot(yaw_deg=0.0)
    stub_body_modules(monkeypatch, robot, holder)
    monkeypatch.setattr(home_body, "acquire_media", lambda: True)
    monkeypatch.setattr(home_body, "signal", types.SimpleNamespace(SIGTERM=15, signal=lambda *_a: None))
    monkeypatch.setattr(sys, "stdin", FakeStdin(stdin_lines))
    thread = threading.Thread(target=home_body.main, daemon=True)
    thread.start()
    deadline = time.monotonic() + 30
    while holder.get("manager") is None and time.monotonic() < deadline:
        time.sleep(0.01)
    return thread


def test_turn_to_moves_head_and_body_together_and_holds(monkeypatch):
    import home_body

    holder = {}
    run_main(monkeypatch, [json.dumps({"command": "listening"})], holder)
    manager = holder["manager"]
    assert manager is not None
    deadline = time.monotonic() + 5
    while not manager.moves and time.monotonic() < deadline:
        time.sleep(0.01)
    assert manager.moves == []

    # Feed the turn now that the loop is running.
    stdin = sys.stdin
    stdin.lines.append(json.dumps({"command": "turn_to", "yaw": 45.0}))
    deadline = time.monotonic() + 30       # a failure limit, not a wait
    while len(manager.moves) < 2 and time.monotonic() < deadline:
        time.sleep(0.01)
    assert len(manager.moves) == 2                     # one move, head and body together (a pan, not stop-start steps), then the hold
    move, hold = manager.moves
    assert move.target_body_yaw == hold.target_body_yaw == pytest.approx(math.radians(45.0))
    assert hold.start_head_pose == hold.target_head_pose == move.target_head_pose
    assert hold.duration == float("inf") and manager.cleared == 1
    assert move.target_head_pose == (0, 0, 0, 0, home_body.HOME_PITCH_DEG, 45.0)
    head_s = home_body.move_seconds()
    assert head_s >= 1.5 * 45.0 / home_body.motion_gate.CEILING_DEG_PER_S     # never over the daemon's limit
    assert head_s < move.duration <= 2 * head_s    # the body comes round after the head, like a person turning to look
    assert move.target_antennas == (0.1, -0.1)
    assert move.start_antennas == (0.1, -0.1)
    assert manager.robot.weights == ["off", home_body.DETECT_WEIGHT]   # reconnected, and it never gets the head
    assert manager.tracking == []


def test_turn_to_lock_true_locks_owner_before_moving(monkeypatch):
    import home_body

    locked = []
    real_lock = home_body.head_control.HeadController.lock
    def lock(owner, yaw):
        locked.append(yaw)
        return real_lock(owner, yaw)
    monkeypatch.setattr(home_body.head_control.HeadController, "lock", lock)
    holder = {}
    run_main(monkeypatch, [json.dumps({"command": "turn_to", "yaw": 60.0, "lock": True})], holder)
    manager = holder["manager"]
    deadline = time.monotonic() + 5
    while not manager.moves and time.monotonic() < deadline:
        time.sleep(0.01)
    assert locked == [60.0]
    assert manager.moves and manager.moves[0].target_head_pose[-1] == 60.0


def test_turn_to_is_skipped_right_after_speak(monkeypatch):
    import home_body

    holder = {}
    run_main(monkeypatch, [], holder)
    manager = holder["manager"]
    stdin = sys.stdin
    stdin.lines.append(json.dumps({"command": "speak"}))
    stdin.lines.append(json.dumps({"command": "turn_to", "yaw": 45.0}))
    deadline = time.monotonic() + 30       # a failure limit, not a wait
    while manager.speaking is not True and time.monotonic() < deadline:
        time.sleep(0.01)
    deadline = time.monotonic() + 5
    while not manager.moves and time.monotonic() < deadline:
        time.sleep(0.01)
    assert manager.moves == []                         # speak came first: the turn is dropped
    assert manager.listening is False                  # apply_state ran for speak


def test_two_turns_within_the_gap_keep_only_the_first(monkeypatch):
    import home_body

    holder = {}
    run_main(monkeypatch, [], holder)
    manager = holder["manager"]
    stdin = sys.stdin
    stdin.lines.append(json.dumps({"command": "turn_to", "yaw": 45.0}))
    stdin.lines.append(json.dumps({"command": "turn_to", "yaw": -45.0}))
    deadline = time.monotonic() + 30       # a failure limit, not a wait
    while len(manager.moves) < 2 and time.monotonic() < deadline:
        time.sleep(0.01)
    time.sleep(0.2)                                    # still inside the 1.5 s gap
    assert len(manager.moves) == 2
    assert {move.target_head_pose[-1] for move in manager.moves} == {45.0}


def test_a_small_change_from_the_current_yaw_is_ignored(monkeypatch):
    monkeypatch.setattr(sys.modules["home_body"], "face_target", lambda: (0.0, 0.12))     # already looking at them
    import home_body

    holder = {}
    run_main(monkeypatch, [], holder)
    manager = holder["manager"]
    robot = manager.robot
    robot.yaw_deg = 44.0                               # already looking almost at 45
    stdin = sys.stdin
    stdin.lines.append(json.dumps({"command": "turn_to", "yaw": 45.0}))
    time.sleep(0.3)
    assert manager.moves == []


def test_turn_to_does_not_reach_apply_state_as_a_tuple(monkeypatch):
    import home_body

    holder = {}
    run_main(monkeypatch, [], holder)
    manager = holder["manager"]
    stdin = sys.stdin
    stdin.lines.append(json.dumps({"command": "turn_to", "yaw": 30.0}))
    deadline = time.monotonic() + 30       # a failure limit, not a wait
    while not manager.moves and time.monotonic() < deadline:
        time.sleep(0.01)
    # apply_state runs for every non look_up command, so thinking-like state stays consistent:
    # the turn leaves listening untouched here because no state command preceded it.
    assert manager.speaking is None or manager.speaking is False


def test_thinking_state_logs_the_turn_decision(capsys):
    import home_client

    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    now = time.monotonic()
    for offset, target in ((0.1, 10.0), (0.2, 12.0), (0.3, 11.0)):
        body.note_direction(now - offset, target)
    body.state("thinking")
    assert "turn: samples=3 spread=[10.0,12.0] target=11.0" in capsys.readouterr().err

    thin = home_client.BodyFeatures(enabled=True)
    thin.proc = FakeProc()
    thin.note_direction(time.monotonic(), 5.0)
    thin.note_direction(time.monotonic(), 90.0)                  # two readings that disagree
    thin.state("thinking")
    assert "turn: no target (samples=2)" in capsys.readouterr().err


def test_body_logs_every_turn_outcome(monkeypatch, capsys):
    import home_body

    holder = {}
    run_main(monkeypatch, [], holder)
    manager = holder["manager"]
    stdin = sys.stdin
    seen = []

    def drain():
        """Collect everything written to stderr since the last call."""
        captured = capsys.readouterr().err
        if captured:
            seen.append(captured)
        return "".join(seen)

    stdin.lines.append(json.dumps({"command": "turn_to", "yaw": 45.0}))
    deadline = time.monotonic() + 30       # a failure limit, not a wait
    while "turn: head 0.0 -> 45.0 deg" not in drain() and time.monotonic() < deadline:     # printed just after the move is queued
        time.sleep(0.01)
    assert "turn: head 0.0 -> 45.0 deg" in drain()

    stdin.lines.append(json.dumps({"command": "turn_to", "yaw": -45.0}))   # still inside the gap
    deadline = time.monotonic() + 30       # a failure limit, not a wait
    while "too soon" not in drain() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert "turn: skipped (too soon)" in drain()

    time.sleep(home_body.TURN_GAP_S + 0.2)                     # let the gap pass
    manager.robot.yaw_deg = -44.0                              # already looking almost at -45
    stdin.lines.append(json.dumps({"command": "turn_to", "yaw": -45.0}))
    deadline = time.monotonic() + 30       # a failure limit, not a wait
    while "already there" not in drain() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert "turn: skipped (already there)" in drain()

    time.sleep(home_body.TURN_GAP_S + 0.2)
    stdin.lines.append(json.dumps({"command": "speak"}))
    stdin.lines.append(json.dumps({"command": "turn_to", "yaw": 20.0}))
    deadline = time.monotonic() + 30       # a failure limit, not a wait
    while "speaking" not in drain() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert "turn: skipped (speaking)" in drain()

def test_turns_while_the_person_is_still_talking_once():
    import home_client

    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    sent = []
    body._enqueue = sent.append
    for i in range(12):
        body.note_direction(100.0 + i * 0.2, 30.0)
        body.turn_early(100.0 + i * 0.2)
    assert [json.loads(line)["yaw"] for line in sent] == [30.0]


def test_asked_to_look_turns_toward_the_last_speaker():
    import home_client

    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    sent = []
    body._enqueue = sent.append
    body.turn_to_speaker(100.0)                      # nothing heard yet: nothing to turn to
    assert sent == []
    for i in range(3):
        body.note_direction(100.0 + i * 0.2, 80.0)
    body.send_turn(80.0, 100.6)                      # the early turn used the readings
    body.turn_to_speaker(105.0)
    assert [json.loads(line)["yaw"] for line in sent] == [80.0, 80.0]


def test_look_up_tilts_without_turning_away(monkeypatch):
    """Looking up for a face must keep facing the same way. It used to point the head straight ahead."""
    import home_body

    holder = {}
    run_main(monkeypatch, [], holder)
    manager = holder["manager"]
    manager.robot.yaw_deg = -60.0
    sys.stdin.lines.append(json.dumps({"command": "look_up"}))
    deadline = time.monotonic() + 30       # a failure limit, not a wait
    while len(manager.moves) < 2 and time.monotonic() < deadline:
        time.sleep(0.01)
    assert [move.target_head_pose[-1] for move in manager.moves] == [pytest.approx(-60.0)] * 2
    assert manager.cleared == 1                        # it runs now, not behind a 20 s hold with a stale pose


def test_turn_trace_records_angles_only(tmp_path, monkeypatch):
    import home_client

    monkeypatch.setattr(home_client, "_get_json", lambda url: {"face_target": {"detected": True, "x": 0.2}})
    path = tmp_path / "trace.log"
    home_client.trace_turn(str(path), {"angle": 1.0, "speech_detected": True},
                           {"head_pose": {"yaw": 0.1}, "body_yaw": 0.0}, False)
    row = json.loads(path.read_text())
    assert set(row) == {"t", "angle", "speech", "head_yaw", "body_yaw", "face", "face_x", "playing"}


def test_face_steering_needs_two_agreeing_looks_and_turns_toward_the_face():
    import home_body

    steer = home_body.FaceSteer()
    assert steer.update((0.6, 0.0)) is None                      # one look is not enough
    yaw, pitch = steer.update((0.6, 0.0))
    assert yaw == pytest.approx(-0.6 * home_body.FACE_GAIN_DEG)                    # picture right is head right
    assert pitch < 0                                                               # nose in the middle: look up to the eyes
    assert steer.update((-0.8, 0.0)) is None                     # jumped across the picture: a flicker
    assert steer.update(None) is None                            # no face: stay, never go home
    level = home_body.NOSE_Y
    assert steer.update((0.05, level)) is None
    assert steer.update((0.05, level)) is None                   # eyes in the middle: leave the head alone


def test_the_face_weight_cannot_move_the_head():
    import home_body

    assert 0 < home_body.DETECT_WEIGHT <= 0.02


def test_the_neck_is_never_wrung_on_the_way():
    import home_body

    assert home_body.body_on_the_way(0.0, 45.0) == pytest.approx(45.0 * home_body.BODY_LEAD_SHARE)
    assert home_body.body_on_the_way(-60.0, 90.0) == pytest.approx(90.0 - home_body.NECK_MAX_DEG)
    assert home_body.body_on_the_way(60.0, -90.0) == pytest.approx(-90.0 + home_body.NECK_MAX_DEG)


def test_idle_stays_on_the_person_and_is_not_frozen():
    import home_body

    class Base:
        def __init__(self, **kwargs):
            pass

    seen = []
    make = lambda *a, **k: seen.append(a) or a
    import random
    random.seed(3)
    idle = home_body.idle_at(Base, make, 40.0, -5.0)()
    poses, antennas, bodies = [], [], []
    for step in range(4000):                                   # 400 s: bursts of life with still rests between
        pose, ant, body = idle.evaluate(step * 0.1)
        poses.append(pose); antennas.append(float(ant[0])); bodies.append(body)
    assert poses[0][4] == pytest.approx(-5.0) and poses[0][5] == pytest.approx(40.0)   # starts where it was
    assert all(abs(p[5] - 40.0) <= 6.0 and abs(p[4] + 5.0) <= 6.0 for p in poses)      # never leaves the person
    assert max(p[4] for p in poses) - min(p[4] for p in poses) > 1.5                   # head is alive (in bursts)
    assert max(antennas) - min(antennas) > 0.2                                          # and so are the antennas
    assert set(bodies) == {bodies[0]}                                                   # the body keeps still


def test_hearing_someone_with_no_face_looks_up_first_and_not_again_at_once():
    import home_body

    search = home_body.Search()
    search.start(-45.0, 100.0)
    assert search.next(None)[0] < -45.0                                          # toward the heard side first
    search.steps = []
    search.start(-45.0, 101.0)
    assert search.steps == []                                                    # not again straight away


def test_the_picture_you_asked_about_is_taken_after_the_turn():
    import home_body

    assert home_body.ask_delay(10.0, 0.0) == home_body.ASK_TURN_WAIT_S       # give the turn time to start
    assert home_body.ask_delay(10.0, 12.5) == pytest.approx(2.5)             # turning: wait for it
    assert home_body.ask_delay(10.0, 60.0) == home_body.ASK_MAX_WAIT_S


def test_one_direction_reading_is_enough_at_the_end_of_a_sentence(monkeypatch):
    import home_client

    features = home_client.BodyFeatures.__new__(home_client.BodyFeatures)
    sent = []
    features.proc = type("P", (), {"poll": lambda self: None})()
    features.turned = False
    features.turn_samples = [(100.0, -64.0)]
    features.turning_until = 0.0
    features.last_target = None
    features.last_scan = 100.0          # a look for the speaker was just asked for
    monkeypatch.setattr(features, "send_turn", lambda target, now, clear=False: sent.append(target), raising=False)
    monkeypatch.setattr(features, "_command", lambda *a: None, raising=False)
    monkeypatch.setattr(home_client.time, "monotonic", lambda: 100.5)
    features.state("thinking")
    assert sent == [-64.0]


def test_the_wake_look_stops_at_the_first_face():
    import home_body

    scan = home_body.WakeScan(started=0.0)
    assert scan.next_stop(0.0) == 0.0
    scan.add([(0.03, 0.0, home_body.NOSE_Y), (0.01, 0.8, 0.0)], 0.0, -10.0)    # the bigger of the two, and stop
    assert scan.next_stop(1.0) is None
    assert scan.target() == (0.0, -10.0)


def test_the_wake_look_with_nobody_ends_at_the_front_level():
    import home_body

    scan = home_body.WakeScan(started=0.0)
    stops = []
    while (stop := scan.next_stop(0.0)) is not None:
        stops.append(stop)
    assert stops[0] == 0.0 and len(stops) >= 7
    assert scan.target() == (0.0, home_body.HOME_PITCH_DEG)


def test_steering_centres_a_face_even_though_the_head_stops_short():
    """The head settles 9 degrees higher than asked. Measuring from the head asked for the same 8 degrees for ever."""
    import home_body

    person_pitch, sag = -18.0, -9.0              # where their eyes are, and how far the head ignores us
    aim, steer, picture_y = (0.0, -17.0), home_body.FaceSteer(chasing=True), None
    for _ in range(40):
        actual = aim[1] + sag
        picture_y = home_body.NOSE_Y + (person_pitch - actual) / 30.0
        step = steer.update((0.0, picture_y))
        if step is not None:
            aim = home_body.next_aim(aim, step)
            steer.moved()
    assert abs(picture_y - home_body.NOSE_Y) <= home_body.FACE_DEADBAND_Y


def test_steering_does_not_bob_when_the_finder_reports_late():
    """Seen on the robot: the head swung 28 degrees up and down because each step was too big for a late reading."""
    import home_body

    person_pitch, sag, tick, late = -18.0, -9.0, home_body.FACE_POLL_S, 0.7
    aim, steer, busy, history = (0.0, -17.0), home_body.FaceSteer(chasing=True), 0.0, []
    for i in range(int(20 / tick)):
        now = i * tick
        history.append(home_body.NOSE_Y + (person_pitch - (aim[1] + sag)) / 18.0)     # 18 degrees per unit and 0.6 s late, measured
        if now < busy:
            continue
        step = steer.update((0.0, history[max(0, len(history) - 1 - int(late / tick))]))
        if step is not None:
            aim = home_body.next_aim(aim, step)
            steer.moved()
            busy = now + 0.35 + home_body.MOVE_SETTLE_S
    last = history[-int(5 / tick):]
    assert max(last) - min(last) < 0.15                                               # it has come to rest
    assert abs(last[-1] - home_body.NOSE_Y) <= 0.15
    assert all(abs(y - home_body.NOSE_Y) <= 0.2 for y in history[int(3 / tick):])     # there within 3 s


def test_small_movements_of_a_face_do_not_twitch_the_head():
    import home_body

    steer, y = home_body.FaceSteer(), home_body.NOSE_Y
    for x, dy in ((0.0, 0.0), (0.28, 0.15), (0.3, -0.2), (-0.25, 0.1), (-0.27, 0.2), (0.35, 0.0)):
        assert steer.update((x, y + dy)) is None
        assert steer.update((x, y + dy)) is None                 # idle swaying and a person shifting: stay
    steer.moved()
    assert steer.update((0.6, y)) is None
    assert steer.update((0.6, y))[0] < 0                          # really off: go
    steer.moved()
    assert steer.update((0.25, y)) is None
    assert steer.update((0.25, y))[0] < 0                         # having started, finish


def test_the_idle_movement_is_smooth_and_quiet():
    import home_body

    class Base:
        def __init__(self, **kwargs):
            pass

    import random
    random.seed(3)
    idle = home_body.idle_at(Base, lambda *a, **k: a, 0.0, 0.0)()
    frames = [idle.evaluate(i * 0.1) for i in range(4000)]
    poses = [f[0] for f in frames]
    for axis in (3, 4, 5):                                       # roll, pitch, yaw: never a visible step
        assert max(abs(b[axis] - a[axis]) for a, b in zip(poses, poses[1:])) < 0.25
    assert max(p[5] for p in poses) - min(p[5] for p in poses) > 1.0          # it does look about (in bursts)
    ant = [float(f[1][0]) for f in frames]
    assert max(abs(b - a) for a, b in zip(ant, ant[1:])) < 0.09              # antennas sway like Pollen's breathing (15 degrees at 0.5 Hz, 0.082 rad a 0.1 s frame at most), never a jump


def test_a_turn_reports_its_real_duration_so_the_loop_waits_for_it(monkeypatch):
    """The gate stretches a fast turn; the loop's busy time must use the stretched time, or the next face step
    cuts the turn off mid-way and restarts it (the jitter seen on 2026-12-15)."""
    import home_body

    holder = {}
    run_main(monkeypatch, [json.dumps({"command": "listening"})], holder)
    manager = holder["manager"]
    sys.stdin.lines.append(json.dumps({"command": "turn_to", "yaw": 45.0}))
    deadline = time.monotonic() + 30       # a failure limit, not a wait
    while not manager.moves and time.monotonic() < deadline:
        time.sleep(0.01)
    assert 45.0 / 60.0 < home_body.move_seconds() <= manager.moves[0].duration     # the head's own arrival time; the body settles after it


def test_the_gate_holds_the_peak_of_a_normal_turn_to_the_ceiling():
    import motion_gate

    took = motion_gate.plan_duration(0.0, 45.0, 0.6)
    assert took >= 1.5 * 45.0 / motion_gate.CEILING_DEG_PER_S and took < 1.125    # faster than at 60, never over the limit
    assert 1.5 * 45.0 / took <= motion_gate.MAX_DEG_PER_S + 1e-9     # peak speed
    assert 6 * 45.0 / took ** 2 <= motion_gate.MAX_ACCEL_DEG_S2 + 1e-9


def test_the_eased_move_never_reverses():
    import home_body

    class Base:
        duration = 2.0

        def evaluate(self, t):
            return t

    easy = home_body.eased(Base)()
    values = [easy.evaluate(i * 0.02) for i in range(101)]
    assert all(b >= a for a, b in zip(values, values[1:]))


def test_stable_target_takes_the_dominant_direction_when_readings_fall_in_two_groups():
    """Step 3 replay: readings in two groups about 40 degrees apart used to give no direction at all."""
    import home_client

    now = 100.0
    readings = [-50.0, -8.0, -49.0, -51.0, -8.5, -50.5, -48.0, -7.5, -52.0, -9.0]     # 6 at the speaker, 4 toward the front
    samples = [(now - 0.1 * i, v) for i, v in enumerate(readings)]
    assert home_client.stable_target(samples, now) == pytest.approx(-50.0, abs=1.5)
    even = [(now, -50.0), (now, -49.0), (now, -8.0), (now, -9.0)]
    assert home_client.stable_target(even, now) is None                     # a true tie still gives no direction


def test_the_early_turn_comes_back_for_each_stretch_of_speech(capsys):
    """Step 3 replay: 54 agreeing readings logged neither a turn nor a reason, because the one-turn flag was never re-armed."""
    import home_client

    body = home_client.BodyFeatures(enabled=False)
    now = 100.0
    for i in range(10):
        body.note_direction(now + 0.2 * i, -50.0)
        body.turn_early(now + 0.2 * i)
    assert body.turned and body.last_target is not None
    body.turning_until = 0.0
    later = now + home_client.TURN_REARM_S + 1
    for i in range(10):                                  # speech never went quiet for LOOK_ONSET_S, so no onset re-armed it
        body.note_direction(later + 0.2 * i, 40.0)
        body.turn_early(later + 0.2 * i)
    assert body.last_target[1] == pytest.approx(40.0)


def test_a_turn_that_does_not_happen_says_why_once(capsys):
    import home_client

    body = home_client.BodyFeatures(enabled=False)
    now = 100.0
    for i in range(6):
        body.note_direction(now + 0.1 * i, [-50.0, 40.0][i % 2])
    body.turn_early(now + 0.6)
    body.turn_early(now + 0.7)
    err = capsys.readouterr().err
    assert err.count("turn: not yet") == 1 and "readings disagree" in err


def _loud(level=3000, n=320):
    return (np.sin(np.arange(n)) * level).astype("<i2")


def _quiet(level=40, n=320):
    return (np.sin(np.arange(n)) * level).astype("<i2")


def test_mic_activity_hears_speech_over_a_noise_floor_and_holds_briefly():
    import home_client

    mic = home_client.MicActivity()
    now = 10.0
    for i in range(50):
        mic.update(_quiet(), now + 0.02 * i)
    assert not mic.active(now + 1.0)                          # the room's hum is not speech
    mic.update(_loud(), now + 1.02)
    assert mic.active(now + 1.1)
    assert not mic.active(now + 1.02 + home_client.MIC_HANGOVER_S + 0.1)    # and it lets go soon after the last loud block


def test_a_direction_reading_counts_when_the_mic_hears_speech_even_if_the_daemon_flag_is_late():
    import home_client

    doa = {"angle": math.pi / 4, "speech_detected": False}
    full = {"head_pose": {"yaw": 0.0}}
    assert home_client.head_target_deg(doa, full) is None                          # the old rule: nothing
    assert home_client.head_target_deg(doa, full, mic_active=True) == pytest.approx(45.0)
    assert home_client.head_target_deg({"speech_detected": False}, full, mic_active=True) is None   # still needs an angle


def test_first_turn_within_two_seconds_when_only_the_mic_says_speech(capsys):
    """Trace replay: the daemon flag came 9 s late; the mic was loud from the first block. Polls are 0.2 s apart."""
    import home_client

    body = home_client.BodyFeatures(enabled=False)
    start = 100.0
    sent_at = None
    for i in range(30):
        now = start + 0.2 * i
        reading = home_client.head_target_deg({"angle": math.pi / 4, "speech_detected": False}, {"head_pose": {"yaw": 0.0}}, mic_active=True)
        body.note_direction(now, reading)
        body.turn_early(now)
        if body.last_target and sent_at is None:
            sent_at = now - start
    assert sent_at is not None and sent_at <= 2.0
    assert body.last_target[1] == pytest.approx(45.0)


def test_the_early_turn_ignores_readings_older_than_a_second():
    import home_client

    body = home_client.BodyFeatures(enabled=False)
    for i in range(6):
        body.note_direction(100.0 + 0.1 * i, -50.0)      # a stale burst
    body.turn_early(103.0)
    assert body.last_target is None


def test_a_bark_is_not_a_speaker_but_still_gives_a_glance_its_direction():
    """Loudness alone turns the head only after a run of speech length (2026-12-18, gate G02: a bark turned the head and held it 21 s)."""
    import home_client

    mic = home_client.MicActivity()
    loud, quiet = np.full(320, 5000, dtype="<i2"), np.zeros(320, dtype="<i2")
    for i in range(int(0.6 / 0.02)):                       # a 0.6 s bark
        mic.update(quiet if i == 0 else loud, 10.0 + i * 0.02)
    assert mic.active(10.6) and not mic.speech_like(10.6)
    body = home_client.BodyFeatures(enabled=False)
    doa, full = {"angle": math.pi / 2 - 0.7, "speech_detected": False}, {"head_pose": {"yaw": 0.0}}
    body.on_poll(10.6, doa, full, mic.speech_like(10.6), False, loud=mic.active(10.6))
    assert body.turn_samples == []                         # no turn toward it
    assert body.recent_direction(10.7) == pytest.approx(40.1, abs=0.5)      # but a glance has its bearing
    speech = home_client.MicActivity()
    for i in range(int(1.4 / 0.02)):                       # a sentence
        speech.update(quiet if i == 0 else loud, 20.0 + i * 0.02)
    assert speech.speech_like(21.4)
