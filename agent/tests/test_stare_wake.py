"""Look to wake on the Reachy: camera pictures go to a worker in its own Python, the shared gate decides, and nothing of it
runs while the setting is off. Synthetic worker answers; no camera and no mediapipe."""
import asyncio
import json
import subprocess
import sys

import stare_feed

import thermal_shed
import pytest


@pytest.fixture(autouse=True)
def nominal_thermal_rate(monkeypatch):
    monkeypatch.setattr(thermal_shed, "SHED", type("Nominal", (), {"vision_hz": 5.0, "idle_still": False})())


AT_ME = {"yaw": 2.0, "pitch": -6.0, "size": 0.2, "eyes": True}


class Worker:
    def __init__(self, answers):
        self.answers, self.asked, self.closed = answers, 0, False

    def ask(self, jpeg):
        self.asked += 1
        return self.answers.pop(0) if self.answers else None

    def close(self):
        self.closed = True


def feed(answers, eligible=lambda: True):
    now, woke, workers = [0.0], [], []
    answers = list(answers)

    def start():
        workers.append(Worker(answers))
        return workers[-1]

    made = stare_feed.StareFeed(lambda: b"jpeg", start, lambda: woke.append(round(now[0], 1)), eligible, clock=lambda: now[0])

    def run(seconds, on=True, sensitivity="medium"):
        for _ in range(int(round(seconds / 0.2))):
            made.step(on, sensitivity)
            now[0] += 0.2

    return made, run, woke, workers


def test_off_starts_no_worker_and_takes_no_picture():
    _, run, woke, workers = feed([AT_ME] * 20)
    run(3.0, on=False)
    assert workers == [] and woke == []


def test_a_held_look_wakes_once():
    _, run, woke, workers = feed([AT_ME] * 40)
    run(4.0)
    assert woke == [0.6] and len(workers) == 1


def test_no_face_and_a_turned_head_do_not_wake():
    _, run, woke, _ = feed([None] * 10 + [dict(AT_ME, yaw=40.0)] * 40)
    run(10.0)
    assert woke == []


def test_the_eye_reading_is_logged_and_does_not_decide(capsys):
    """On the robot it read 0.00 then 0.98 on one face within seconds and turned every look away (2026-12-21)."""
    _, run, woke, _ = feed([dict(AT_ME, eyes=False, read="blink 0.98, eyeLookOutLeft 1.00")] * 20)
    run(3.0)
    assert woke == [0.6] and "blink 0.98" in capsys.readouterr().err


def test_nothing_is_looked_at_while_the_bot_may_not_be_addressed():
    _, run, woke, workers = feed([AT_ME] * 40, eligible=lambda: False)
    run(4.0)
    assert workers == [] and woke == []


def test_turning_it_off_stops_the_worker():
    _, run, _, workers = feed([AT_ME] * 40)
    run(0.6)
    run(0.4, on=False)
    assert workers[0].closed


def test_a_missing_model_says_what_to_do_and_waits(capsys):
    calls, now = [], [0.0]

    def start():
        calls.append(1)
        raise FileNotFoundError("no python")

    made = stare_feed.StareFeed(lambda: b"jpeg", start, lambda: None, lambda: True, clock=lambda: now[0])
    for _ in range(20):
        made.step(True, "medium")
        now[0] += 0.2
    assert len(calls) == 1 and "stare-setup.sh" in capsys.readouterr().err


def test_the_worker_protocol_is_length_then_picture_then_one_line():
    echo = ("import sys,json,struct\n"
            "while True:\n"
            "    head=sys.stdin.buffer.read(4)\n"
            "    if len(head)<4: break\n"
            "    body=sys.stdin.buffer.read(struct.unpack('>I',head)[0])\n"
            "    print(json.dumps({'faces':[{'yaw':len(body),'pitch':0,'size':0.2,'eyes':True}]}),flush=True)\n")
    worker = stare_feed.Worker([sys.executable, "-c", echo])
    try:
        assert worker.ask(b"abc")[0]["yaw"] == 3
        assert worker.ask(b"abcdef")[0]["yaw"] == 6
    finally:
        worker.close()


def test_the_body_does_not_import_the_feed_while_off():
    code = "import sys; sys.path.insert(0,'agent'); import home_body; print('stare_feed' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True).stdout.strip()
    assert out == "False"


def test_the_client_keeps_the_setting_and_tells_the_body():
    import home_client

    sent = []
    body = home_client.BodyFeatures()
    body.proc = type("P", (), {"poll": lambda self: None})()
    body._enqueue = sent.append
    try:
        body.set_stare(True, "high")
        assert home_client.BodyFeatures.stare == (True, "high")
        assert json.loads(sent[-1]) == {"command": "stare", "on": True, "sensitivity": "high"}
    finally:
        home_client.BodyFeatures.stare = (False, "medium")


def test_a_stare_tells_home_who_woke_it():
    import home_client

    sent = []

    class Socket:
        async def send(self, text):
            sent.append(json.loads(text))

    asyncio.run(home_client.send_stare(Socket()))
    assert sent == [{"type": "woke", "woke": "stare"}]


def test_agent_env_turns_it_on_without_home():
    code = "import sys; sys.path.insert(0,'agent'); import home_client; print(home_client.BodyFeatures.stare)"
    env = dict(__import__("os").environ, AGENT_WAKE_STARE="1", AGENT_WAKE_STARE_SENSITIVITY="low")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env).stdout.strip()
    assert out == "(True, 'low')"


def test_camera_off_keeps_the_look_detector_off():
    import types

    import agent_service
    import body_features
    import home_client

    sent = []
    class Body:
        camera_off = False

        def set_stare(self, on, level):
            sent.append(on)

    fake = types.SimpleNamespace(home=types.SimpleNamespace(features=lambda update: home_client.apply_features(Body(), update)))
    body_features.BodyFeatures.stare = (False, "medium")
    body_features.BodyFeatures.camera_off = False
    for values in ({"robot.wake.stare": True}, {"robot.vision": "none"}, {"robot.vision": "continual"}):
        agent_service.Companion.stare_settings(fake, values)
    assert sent == [True, False, True]


def test_every_stage_is_logged_so_a_break_is_visible(capsys):
    """Owner, 2026-12-21: look to wake had never been seen to work and the log said nothing about where it stopped."""
    seen = [True]
    _, run, woke, _ = feed([dict(AT_ME, size=0.04)] * 3 + [None] * 3 + [dict(AT_ME, yaw=40.0)] * 3 + [AT_ME] * 10,
                           eligible=lambda: seen[0])
    run(4.0)
    seen[0] = False
    run(0.4)
    seen[0] = True
    run(10.0)
    said = capsys.readouterr().err
    for stage in ("watching, sensitivity medium", "the detector finds no face now", "size 0.04", "too small or too far",
                  "turned to the side", "looking at me", "held a look 0.6 s: waking", "paused (no face in view", "pictures read"):
        assert stage in said, (stage, said)
    assert woke


def test_a_level_face_seen_from_below_counts_as_a_look():
    """On the robot a person looking at it read pitch -27 to +9: the robot sits below the face (2026-12-21)."""
    for pitch in (-7.0, -27.0, -29.0, 8.0):
        _, run, woke, _ = feed([dict(AT_ME, pitch=pitch)] * 20)
        run(3.0)
        assert woke == [0.6], pitch
    for pitch in (-40.0, 12.0):                       # chin on the chest, or looking over the robot
        _, run, woke, _ = feed([dict(AT_ME, pitch=pitch)] * 20)
        run(3.0)
        assert woke == [], pitch


def test_two_people_glancing_in_turn_never_add_up_to_a_look():
    """A couch with two people: each glances for under half a second, one after the other. Nobody held a look."""
    left, right = dict(AT_ME, x=0.25), dict(AT_ME, x=0.75)
    left_away, right_away = dict(left, yaw=50.0), dict(right, yaw=50.0)
    frames = ([[left, right_away]] * 2 + [[left_away, right]] * 2) * 9
    _, run, woke, _ = feed(frames)
    run(7.0)
    assert woke == []


def test_one_of_two_people_holding_a_look_wakes_it_once():
    looking, other = dict(AT_ME, x=0.25), dict(AT_ME, x=0.75, yaw=50.0)
    _, run, woke, _ = feed([[other, looking]] * 40)
    run(6.0)
    assert woke == [0.6]


def test_pictures_cross_as_plain_pixels_at_the_reading_size():
    """A JPEG took 350 to 500 ms a picture to make on the robot; plain pixels shrunk by whole steps take a few ms."""
    import struct

    class Frame:
        shape = (720, 1280, 3)

        def __getitem__(self, key):
            rows, cols, _ = key
            small = Frame()
            small.shape = (len(range(720)[rows]), len(range(1280)[cols]), 3)
            return small

        def tobytes(self):
            return b"p" * (self.shape[0] * self.shape[1] * 3)

    sent = stare_feed.raw_picture(Frame())
    assert sent[:4] == stare_feed.RAW and struct.unpack(">HH", sent[4:8]) == (640, 360) and len(sent) == 8 + 640 * 360 * 3
    assert stare_feed.raw_picture(None) is None


def test_a_part_turned_head_counts_only_when_the_eyes_come_back():
    """The owner at his desk, looking at the robot: head yaw -16 to -34, eyes turned back 0.7 to 0.97 (2026-12-21)."""
    for face, wakes in ((dict(AT_ME, yaw=-24.0, eye_turn=0.8), True), (dict(AT_ME, yaw=24.0, eye_turn=-0.8), True),
                        (dict(AT_ME, yaw=-24.0, eye_turn=0.0), False), (dict(AT_ME, yaw=-24.0, eye_turn=-0.8), False),
                        (dict(AT_ME, yaw=-34.0, eye_turn=0.9), True), (dict(AT_ME, yaw=-50.0, eye_turn=0.9), False),
                        (dict(AT_ME, pitch=8.0), True), (dict(AT_ME, pitch=14.0), False)):
        _, run, woke, _ = feed([face] * 20)
        run(3.0)
        assert bool(woke) is wakes, face


def test_the_face_question_is_asked_rarely_while_faces_are_read():
    """It costs a call to the daemon; asked on every picture it halved the pictures a second on the robot."""
    asked = []
    _, run, woke, _ = feed([AT_ME] * 40, eligible=lambda: asked.append(1) or True)
    run(4.0)
    assert woke and len(asked) <= 5


def test_pictures_come_faster_while_a_look_is_being_held():
    """Five pictures a second made a 0.5 s hold take 0.6 s: the fourth picture was the first one late enough (2026-12-22)."""
    made, _, woke, _ = feed([AT_ME] * 40)
    assert made.every(0.0) == stare_feed.EVERY_S                 # nobody looking: the slow pace
    made.step(True, "medium")
    assert made.every(0.0) == stare_feed.LOOK_EVERY_S <= 0.1     # a look has begun: the hold is timed closely
    assert made.every(5.0) == stare_feed.EVERY_S                 # a long stare does not keep the fast pace


def test_a_held_look_wakes_at_the_hold_with_fast_pictures():
    now, woke = [0.0], []
    made = stare_feed.StareFeed(lambda: b"jpeg", lambda: Worker([AT_ME] * 40), lambda: woke.append(round(now[0], 2)),
                                lambda: True, clock=lambda: now[0])
    for _ in range(40):
        made.step(True, "medium")
        now[0] = round(now[0] + made.every(now[0]), 3)
    assert woke and woke[0] <= 0.5


def test_the_client_hears_of_a_look_within_a_twentieth_of_a_second():
    import home_client
    assert home_client.STARE_POLL_S <= 0.05


def test_plan_jw7_default_worker_does_not_install(monkeypatch):
    """The packages are installed at setup time, not inside the running agent: default_worker must not spawn a setup process."""
    import os
    import tempfile

    spawns = []

    class Popen:
        def __init__(self, argv, **kwargs):
            spawns.append(argv)
            raise OSError("spawned in the test")

    monkeypatch.setattr(stare_feed.subprocess, "Popen", Popen)
    with tempfile.TemporaryDirectory() as tmp:
        home = os.path.join(tmp, "home")
        os.makedirs(os.path.join(home, "maipai-agent", "stare"))
        monkeypatch.setattr(stare_feed.os.path, "expanduser", lambda p: home)
        # Both the venv python and the model are missing: the old code kicked off stare-setup.sh here.
        with pytest.raises(FileNotFoundError):
            stare_feed.default_worker()
        assert not spawns, f"default_worker spawned a setup process: {spawns}"


def test_default_worker_starts_the_detector_when_it_is_installed(monkeypatch):
    started = []
    monkeypatch.setattr(stare_feed.os.path, "exists", lambda _path: True)
    monkeypatch.setattr(stare_feed, "Worker", lambda argv: started.append(argv) or "worker")
    assert stare_feed.default_worker() == "worker"
    assert started[0][2].endswith("stare_worker.py")
