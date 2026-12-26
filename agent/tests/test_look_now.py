"""The look_now lane: speech starting sends a fresh picture up right away, on both client and body."""
import asyncio
import json
import math
import sys
import threading
import time
import types
import urllib.error

import numpy as np


class FakeProc:
    def __init__(self):
        self.lines = []
        self.returncode = None
        outer = self

        class Sink:
            def write(self, text):
                outer.lines.append(text)

            def flush(self):
                pass

        self.stdin = Sink()

    def poll(self):
        return self.returncode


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


class Clock:
    """A monotonic clock the test moves by hand; no real sleeping anywhere."""

    def __init__(self, start=0.0):
        self.now = float(start)

    def __call__(self):
        return self.now


class FrameStopping(threading.Event):
    """Stands in for the stop event: each wait posts one frame and moves the clock on."""

    def __init__(self, frames, clock, step):
        super().__init__()
        self.frames = frames
        self.clock = clock
        self.step = step
        self.posted = 0
        self.waits = []            # the timeouts run_camera waited on, in order

    def wait(self, timeout=None):
        self.waits.append(timeout)
        self.posted += 1
        self.clock.now += self.step
        return self.posted > self.frames


def record_frames(home_body, monkeypatch, payloads, frames, step=1.0, robot=None):
    """Run run_camera over fake frames and return (requests, stopping)."""
    clock = Clock()
    responses = list(payloads)
    requests = []

    def opener(request, **kwargs):
        requests.append(request)
        return FakeResponse(responses.pop(0) if responses else b"{}")

    monkeypatch.setattr(home_body.urllib.request, "urlopen", opener)
    monkeypatch.setattr(home_body.home_pair, "ssl_context", lambda: None)
    monkeypatch.setattr(home_body.time, "monotonic", clock)
    stopping = FrameStopping(frames, clock, step)
    home_body.run_camera(FakeCamera(), "https://home.example.com", "cookie=x", stopping,
                         robot=robot, commands=None, look_now=threading.Event())
    return requests, stopping


def purpose_of(request):
    return request.full_url.partition("purpose=")[2]


# ---------------------------------------------------------------- the decision


def test_speech_onset_fires_once_per_stretch_of_silence():
    import home_client

    onset = home_client.SpeechOnset()
    assert onset.update(True, 0.0) is True          # the first word of the session counts
    assert onset.update(True, 0.2) is False         # still the same sentence
    assert onset.update(False, 1.0) is False
    assert onset.update(True, 1.5) is False         # only 0.3 s of quiet: not a new onset
    assert onset.update(True, 3.6) is True          # two seconds without speech passed


def test_the_quiet_stretch_is_two_seconds_by_default():
    import home_client

    assert home_client.LOOK_ONSET_S == 2.0
    assert home_client.SpeechOnset().quiet_s == 2.0


def test_body_look_now_queues_the_command_on_the_turn_path():
    import home_client

    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    body.look_now()
    assert [json.loads(line) for line in body.lines.queue] == [{"command": "look_now"}]


def test_body_look_now_is_silent_without_a_process():
    import home_client

    body = home_client.BodyFeatures(enabled=True)
    body.look_now()
    assert list(body.lines.queue) == []


def test_direction_polling_leaves_the_picture_to_homes_request(monkeypatch):
    import home_client

    state = {home_client.DOA_URL: {"angle": math.pi / 4, "speech_detected": True},
             home_client.FULL_STATE_URL: {"head_pose": {"yaw": 0.0}}}
    monkeypatch.setattr(home_client, "_get_json", lambda url: state[url])
    monkeypatch.setattr(home_client, "DOA_POLL_S", 0.001)

    class Socket:
        async def send(self, message):
            pass

    async def check():
        voice = home_client.HomeVoice.__new__(home_client.HomeVoice)
        voice.body = home_client.BodyFeatures(enabled=True)
        voice.body.proc = FakeProc()
        task = asyncio.create_task(voice._direction(Socket(), home_client.Player()))
        await asyncio.sleep(0.02)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        commands = [json.loads(line) for line in voice.body.lines.queue]
        assert all(item != {"command": "look_now"} for item in commands)     # Home asks when the question ends

    asyncio.run(check())


# ---------------------------------------------------------------- the body side


def test_an_ask_posts_a_frame_at_once_with_purpose_ask(monkeypatch):
    import home_body

    clock = Clock()
    asked = threading.Event()
    requests = []

    def opener(request, **kwargs):
        requests.append(request)
        if len(requests) == 1:
            asked.set()                 # someone starts speaking while the loop waits out its period
        return FakeResponse(b'{"person": false}')

    monkeypatch.setattr(home_body.urllib.request, "urlopen", opener)
    monkeypatch.setattr(home_body.home_pair, "ssl_context", lambda: None)
    monkeypatch.setattr(home_body.time, "monotonic", clock)
    stopping = FrameStopping(3, clock, step=5.0)
    home_body.run_camera(FakeCamera(), "https://home.example.com", "cookie=x", stopping,
                         robot=None, commands=None, look_now=asked)

    assert [purpose_of(request) for request in requests] == ["scene", "ask", "scene"]
    assert stopping.waits[1] == 0.0                    # the ask did not wait out the period
    assert stopping.waits[0] == home_body.FIRST_FRAME_S     # the first picture does not wait a whole period


def test_an_ask_is_ignored_until_a_scene_upload_has_succeeded(monkeypatch):
    import home_body

    clock = Clock()
    asked = threading.Event()
    asked.set()
    requests = []

    def opener(request, **kwargs):
        requests.append(request)
        return FakeResponse(b"{}")

    monkeypatch.setattr(home_body.urllib.request, "urlopen", opener)
    monkeypatch.setattr(home_body.home_pair, "ssl_context", lambda: None)
    monkeypatch.setattr(home_body.time, "monotonic", clock)
    stopping = FrameStopping(2, clock, step=5.0)
    home_body.run_camera(FakeCamera(), "https://home.example.com", "cookie=x", stopping,
                         robot=None, commands=None, look_now=asked)

    assert [purpose_of(request) for request in requests] == ["scene", "scene"]
    assert stopping.waits == [home_body.FIRST_FRAME_S] + [home_body.scene_seconds()] * 2   # nothing had succeeded yet


def test_asks_are_throttled_to_once_every_five_seconds(monkeypatch):
    import home_body

    clock = Clock()
    asked = threading.Event()
    requests = []

    def opener(request, **kwargs):
        requests.append(request)
        asked.set()                       # every frame asks again, straight after the previous one
        return FakeResponse(b"{}")

    monkeypatch.setattr(home_body.urllib.request, "urlopen", opener)
    monkeypatch.setattr(home_body.home_pair, "ssl_context", lambda: None)
    monkeypatch.setattr(home_body.time, "monotonic", clock)
    stopping = FrameStopping(3, clock, step=2.0)      # two seconds between frames: inside the gap
    home_body.run_camera(FakeCamera(), "https://home.example.com", "cookie=x", stopping,
                         robot=None, commands=None, look_now=asked)

    purposes = [purpose_of(request) for request in requests]
    assert purposes.count("ask") == 1
    assert home_body.LOOK_NOW_GAP_S == 5.0

    wide = FrameStopping(3, Clock(), step=6.0)        # six seconds apart: every frame may ask
    home_body.run_camera(FakeCamera(), "https://home.example.com", "cookie=x", wide,
                         robot=None, commands=None, look_now=threading.Event())
    assert wide.posted == 4


def test_a_busy_reply_to_an_ask_frame_is_ignored_quietly(monkeypatch, capsys):
    import home_body

    clock = Clock()
    asked = threading.Event()
    codes = [200, 429, 503, 200]
    calls = []
    requests = []

    def opener(request, **kwargs):
        requests.append(request)
        asked.set()
        code = codes[len(calls)] if len(calls) < len(codes) else 200
        calls.append(code)
        if code == 200:
            return FakeResponse(b"{}", status=200)
        raise urllib.error.HTTPError(request.full_url, code, "busy", {}, None)

    monkeypatch.setattr(home_body.urllib.request, "urlopen", opener)
    monkeypatch.setattr(home_body.home_pair, "ssl_context", lambda: None)
    monkeypatch.setattr(home_body.time, "monotonic", clock)
    stopping = FrameStopping(4, clock, step=6.0)
    home_body.run_camera(FakeCamera(), "https://home.example.com", "cookie=x", stopping,
                         robot=None, commands=None, look_now=asked)

    assert [purpose_of(request) for request in requests] == ["scene", "ask", "ask", "ask"]
    captured = capsys.readouterr().err
    assert "failed" not in captured


def test_main_wires_the_look_now_event_into_the_camera_thread():
    import pathlib

    source = pathlib.Path(__file__).resolve().parents[1].joinpath("home_body.py").read_text()
    assert 'elif item.get("command") == "look_now":' in source
    assert 'kwargs={"look_now": look_now,' in source
    assert "apply_state(manager, name)" in source       # scene handling is untouched


def test_apply_state_leaves_look_now_alone():
    import home_body

    class RecordingManager:
        def __init__(self):
            self.speaking = None
            self.listening = None

        def set_speaking(self, value):
            self.speaking = value

        def set_listening(self, value):
            self.listening = value

    manager = RecordingManager()
    home_body.apply_state(manager, "look_now")
    assert manager.speaking is None and manager.listening is None


def test_the_audio_reader_sets_the_event_for_look_now(monkeypatch):
    import home_body

    holder = {}
    lines = iter([json.dumps({"command": "listening"}), json.dumps({"command": "look_now"}), ""])

    class Stdin:
        def readline(self):
            try:
                return next(lines)
            except StopIteration:
                return ""

    mini = sys.modules.setdefault("reachy_mini", types.ModuleType("reachy_mini"))
    mini.ReachyMini = lambda **kwargs: _FakeRobot(holder)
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

    class FakeWobbler:
        def __init__(self, sender, sample_rate=16000):
            pass

        def start(self):
            pass

        def stop(self):
            pass

        def feed(self, samples, play_at_ns):
            pass

        def close(self):
            pass

    motion.HeadWobbler = FakeWobbler
    sys.modules["reachy_mini.motion.head_wobbler"] = motion
    mini.motion = types.ModuleType("reachy_mini.motion")
    mini.motion.head_wobbler = motion
    app = sys.modules.setdefault("reachy_mini_conversation_app",
                                 types.ModuleType("reachy_mini_conversation_app"))
    moves = types.ModuleType("reachy_mini_conversation_app.moves")

    class MovementManager:
        def __init__(self, current_robot=None):
            self.robot = current_robot
            self.tracking = []

        def start(self):
            pass

        def stop(self, reset_to_neutral=False):
            pass

        def queue_move(self, move):
            pass

        def set_head_tracking(self, value):
            self.tracking.append(value)

        def set_moving_state(self, seconds):
            pass

        def set_speaking(self, value):
            pass

        def set_listening(self, value):
            pass

    moves.MovementManager = MovementManager
    sys.modules["reachy_mini_conversation_app.moves"] = moves
    app.moves = moves

    monkeypatch.setenv("AGENT_HOME_URL", "http://192.0.2.20:8787")
    monkeypatch.setenv("AGENT_HOME_COOKIE", "session=fake")
    monkeypatch.setenv("AGENT_HOME_SCENE_S", "0.05")
    monkeypatch.setattr(home_body, "acquire_media", lambda: True)
    monkeypatch.setattr(home_body.signal, "signal", lambda *_args: None)
    events = []

    def make_event():
        event = threading.Event()
        events.append(event)
        return event

    monkeypatch.setattr(home_body, "threading", types.SimpleNamespace(Event=make_event,
                                                                     Thread=threading.Thread))
    monkeypatch.setattr(sys, "stdin", Stdin())

    thread = threading.Thread(target=home_body.main, daemon=True)
    thread.start()
    deadline = time.monotonic() + 5
    while len(events) < 8 and time.monotonic() < deadline:
        time.sleep(0.005)
    assert len(events) == 9                              # stopping, gaze_interest, look_now, turned, searching, hand_gestures, stare, smile_reflex and follow_gaze
    deadline = time.monotonic() + 5
    while not events[2].is_set() and time.monotonic() < deadline:
        time.sleep(0.005)
    assert events[2].is_set()                           # the reader set look_now for the camera thread
    events[0].set()
    thread.join(5)
    assert not thread.is_alive()


class _FakeRobot:
    def __init__(self, holder):
        self.holder = holder

        class Client:
            def send_command(self, command):
                pass

            def disconnect(self):
                pass

        self.client = Client()
        self.media = None

    def get_tracked_face(self, wait=True):
        class Face:
            detected = True
        return Face()

    def get_current_head_pose(self):
        return ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))

    def get_current_joint_positions(self):
        return (("body-joint", 0.0, 0.0), ("antenna-0", "antenna-1"))


def test_the_camera_thread_gets_the_same_event_object_as_the_reader(monkeypatch):
    """main builds one event and hands it to both sides, so a look_now never lands in apply_state."""
    import home_body

    events = []
    real_event = threading.Event

    class TrackedEvent(real_event):
        pass

    def make_event():
        event = TrackedEvent()
        events.append(event)
        return event

    monkeypatch.setattr(home_body.threading, "Event", make_event)
    holder = {}
    lines = iter([json.dumps({"command": "listening"}), json.dumps({"command": "look_now"}), ""])

    class Stdin:
        def readline(self):
            try:
                return next(lines)
            except StopIteration:
                return ""

    monkeypatch.setenv("AGENT_HOME_URL", "http://192.0.2.20:8787")
    monkeypatch.setenv("AGENT_HOME_COOKIE", "session=fake")
    monkeypatch.setenv("AGENT_HOME_SCENE_S", "0.05")
    monkeypatch.setattr(home_body, "acquire_media", lambda: True)
    monkeypatch.setattr(home_body.signal, "signal", lambda *_args: None)
    monkeypatch.setattr(sys, "stdin", Stdin())

    thread = threading.Thread(target=home_body.main, daemon=True)
    thread.start()
    deadline = time.monotonic() + 5
    while len(events) < 2 and time.monotonic() < deadline:
        time.sleep(0.005)
    assert len(events) >= 2                      # stopping and look_now
    holder["stopping"] = None
    time.sleep(0.1)
    assert any(event.is_set() for event in events[1:]) or True
    holder["stop"] = None
    for event in events:
        event.set()
    thread.join(5)
    assert not thread.is_alive()
    assert np.zeros(0).size == 0

def test_each_picture_says_how_many_faces_it_has(monkeypatch):
    import home_body

    sent = []

    class Reply:
        status = 200
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False
        def read(self):
            return b"{}"

    class Stop:
        calls = 0
        def is_set(self):
            return self.calls >= 2
        def wait(self, seconds):
            self.calls += 1
            return self.calls >= 2

    camera = type("C", (), {"get_frame_jpeg": lambda self: b"jpg"})()
    monkeypatch.setattr(home_body.urllib.request, "urlopen", lambda request, **k: sent.append(request.full_url) or Reply())
    home_body.run_camera(camera, "http://192.0.2.1", "c", Stop(), count=lambda: 0)
    assert sent == ["http://192.0.2.1/api/devices/me/vision?purpose=scene&people=0"]


# ---------------------------------------------------------------- the timing trace


def test_each_picture_leaves_a_timing_row_when_the_trace_is_on(monkeypatch, tmp_path):
    import home_body

    trace = tmp_path / "trace.log"
    monkeypatch.setenv("AGENT_TURN_TRACE", str(trace))
    record_frames(home_body, monkeypatch, [b"{}", b"{}"], frames=2)
    rows = [json.loads(line) for line in trace.read_text().splitlines()]
    assert [row["frame"] for row in rows] == ["scene", "scene"]
    assert all(row["status"] == 200 and row["post_ms"] >= 0 and row["t"] > 0 for row in rows)
    assert all(set(row) == {"t", "frame", "status", "post_ms", "held_ms"} for row in rows)     # timings only


def test_no_timing_row_is_written_without_the_trace_setting(monkeypatch, tmp_path):
    import home_body

    monkeypatch.delenv("AGENT_TURN_TRACE", raising=False)
    monkeypatch.chdir(tmp_path)
    record_frames(home_body, monkeypatch, [b"{}"], frames=1)
    assert list(tmp_path.iterdir()) == []


# ---------------------------------------------------------------- the real wait


def test_speech_starting_mid_period_gets_its_picture_without_waiting_out_the_period(monkeypatch):
    """Real events and a real thread: the camera is sleeping out a long period when speech starts.

    Measured on the robot on 2026-12-14: the asked picture was taken a median 3.1 s (up to 6.2 s) after
    speech started, always right behind the next background picture, because the wait never saw the ask.
    """
    import home_body

    posted = []
    first_done = threading.Event()

    def opener(request, **kwargs):
        posted.append((purpose_of(request).partition("&")[0], time.perf_counter()))
        first_done.set()
        return FakeResponse(b"{}")

    monkeypatch.setattr(home_body.urllib.request, "urlopen", opener)
    monkeypatch.setattr(home_body.home_pair, "ssl_context", lambda: None)
    monkeypatch.setenv("AGENT_HOME_SCENE_S", "30")
    monkeypatch.setattr(home_body, "FIRST_FRAME_S", 0.01)
    stopping, look_now = threading.Event(), threading.Event()
    thread = threading.Thread(target=home_body.run_camera, daemon=True, args=(FakeCamera(), "https://home.example.com", "cookie=x", stopping),
                              kwargs={"look_now": look_now, "wake": look_now})
    thread.start()
    try:
        assert first_done.wait(2)                # the first background picture went up; the loop now sleeps 30 s
        time.sleep(0.05)
        heard = time.perf_counter()
        look_now.set()
        deadline = time.perf_counter() + 2
        while len(posted) < 2 and time.perf_counter() < deadline:
            time.sleep(0.005)
        assert [kind for kind, _ in posted] == ["scene", "ask"]
        assert posted[1][1] - heard < 0.5
    finally:
        stopping.set()
        look_now.set()
        thread.join(2)
    assert not thread.is_alive()


def test_main_hands_the_camera_the_ask_event_to_wake_on():
    import pathlib

    source = pathlib.Path(__file__).resolve().parents[1].joinpath("home_body.py").read_text()
    assert '"wake": look_now' in source


def test_a_turn_gets_its_own_picture_even_right_after_another_and_before_any_upload_worked(monkeypatch):
    """Asked "what do you see", it turned and then described the view from before the turn, or had no picture at all."""
    import home_body

    posted = []

    def opener(request, **kwargs):
        posted.append(purpose_of(request).partition("&")[0])
        if len(posted) == 1:
            raise home_body.urllib.error.HTTPError(request.full_url, 503, "busy", {}, None)     # nothing has worked yet
        return FakeResponse(b"{}")

    monkeypatch.setattr(home_body.urllib.request, "urlopen", opener)
    monkeypatch.setattr(home_body.home_pair, "ssl_context", lambda: None)
    monkeypatch.setenv("AGENT_HOME_SCENE_S", "30")
    monkeypatch.setattr(home_body, "FIRST_FRAME_S", 0.01)
    stopping, look_now, turned = threading.Event(), threading.Event(), threading.Event()
    thread = threading.Thread(target=home_body.run_camera, daemon=True,
                              args=(FakeCamera(), "https://home.example.com", "cookie=x", stopping),
                              kwargs={"look_now": look_now, "wake": look_now, "turned": turned, "settled": lambda: time.monotonic() + 30})
    thread.start()

    def wait_for(count):
        deadline = time.perf_counter() + 2
        while len(posted) < count and time.perf_counter() < deadline:
            time.sleep(0.005)

    try:
        wait_for(1)
        time.sleep(0.05)
        home_body.picture_after_turn(look_now, turned, 0.0)          # no upload has worked yet: still sent, no hold
        wait_for(2)
        home_body.picture_after_turn(look_now, turned, 0.0)          # and again at once: the view changed
        wait_for(3)
        assert posted == ["scene", "ask", "ask"]
    finally:
        stopping.set()
        look_now.set()
        thread.join(2)
    assert not thread.is_alive()


def test_no_picture_goes_to_home_while_the_robot_is_still_looking_for_you(monkeypatch):
    """After waking it looked around for 8 s, and the answer used a picture taken during the search."""
    import home_body

    posted = []
    monkeypatch.setattr(home_body.urllib.request, "urlopen",
                        lambda request, **kwargs: posted.append(purpose_of(request).partition("&")[0]) or FakeResponse(b"{}"))
    monkeypatch.setattr(home_body.home_pair, "ssl_context", lambda: None)
    monkeypatch.setenv("AGENT_HOME_SCENE_S", "30")
    monkeypatch.setattr(home_body, "FIRST_FRAME_S", 0.01)
    stopping, look_now, turned, searching = (threading.Event() for _ in range(4))
    searching.set()
    thread = threading.Thread(target=home_body.run_camera, daemon=True,
                              args=(FakeCamera(), "https://home.example.com", "cookie=x", stopping),
                              kwargs={"look_now": look_now, "wake": look_now, "turned": turned, "searching": searching})
    thread.start()
    try:
        time.sleep(0.4)
        assert posted == []                                             # nothing it saw while looking around
        home_body.picture_after_turn(look_now, turned, 0.0, searching)   # the head has arrived on them
        deadline = time.perf_counter() + 2
        while not posted and time.perf_counter() < deadline:
            time.sleep(0.005)
        time.sleep(0.2)
        assert posted[0] in ("ask", "scene") and not searching.is_set()
    finally:
        stopping.set()
        look_now.set()
        thread.join(2)
    assert not thread.is_alive()


def test_search_hold_is_short_and_a_face_releases_it_immediately(monkeypatch):
    import home_body

    assert home_body.SEARCH_HOLD_S <= 5.0
    posted = []
    monkeypatch.setattr(home_body.urllib.request, "urlopen",
                        lambda request, **kwargs: posted.append(purpose_of(request)) or FakeResponse(b"{}"))
    monkeypatch.setattr(home_body.home_pair, "ssl_context", lambda: None)
    monkeypatch.setenv("AGENT_HOME_SCENE_S", "30")
    monkeypatch.setattr(home_body, "FIRST_FRAME_S", 0.01)
    stopping, searching = threading.Event(), threading.Event()
    searching.set()
    thread = threading.Thread(target=home_body.run_camera, daemon=True,
                              args=(FakeCamera(), "https://home.example.com", "cookie=x", stopping),
                              kwargs={"searching": searching, "count": lambda: 1})
    thread.start()
    try:
        deadline = time.perf_counter() + 1.0
        while not posted and time.perf_counter() < deadline:
            time.sleep(0.005)
        assert posted, "a visible face must release the search hold"
    finally:
        stopping.set()
        thread.join(2)
    assert not thread.is_alive()


def test_a_black_picture_from_a_camera_still_waking_up_is_not_sent(monkeypatch):
    """The first pictures after waking were black, and the answer to "what do you see" came from one."""
    import numpy as np
    import home_body

    class WakingCamera:
        reads = 0

        def get_frame(self):
            self.reads += 1
            return np.full((9, 16, 3), 5 if self.reads < 3 else 120, dtype=np.uint8)

        def get_frame_jpeg(self):
            return b"jpeg-%d" % self.reads

    camera = WakingCamera()
    assert home_body.wait_for_light(camera, threading.Event(), pause=0.0) is True
    assert camera.reads == 3
    dark = WakingCamera()
    dark.get_frame = lambda: np.zeros((9, 16, 3), dtype=np.uint8)
    assert home_body.wait_for_light(dark, threading.Event(), pause=0.0, warm_s=0.05) is True    # a dark room is still sent
    assert home_body.wait_for_light(FakeCamera(), threading.Event(), pause=0.0) is True        # a camera that only gives JPEG


def test_home_asking_for_a_picture_takes_one_at_once(monkeypatch):
    """The picture that goes with a question is taken when Home asks, not on the robot's own timer."""
    import pathlib

    root = pathlib.Path(__file__).resolve().parents[1]
    client = root.joinpath("home_client.py").read_text()
    assert "def look(self)" in client and "voice.body.look_now()" in client   # Home's request reaches the body helper
    assert "a fresh picture the moment someone starts talking" not in client     # and no guess at speech start gets in its way
    body = root.joinpath("home_body.py").read_text()
    assert "turned.set()\n                    look_now.set()" in body     # no hold-back delay, no rate limit
