"""While Home takes a clip of what it hears, the antennas show a sign for it and then let go."""
import json
import math
import time

import numpy as np

import home_body
import home_client
from test_home_cue_wiring import listen, wait_for
from test_listening_pose import Move, pose, run
from test_turn_to import FakeProc, run_main


def test_plan_p81_a_clip_home_asks_for_tells_the_body_it_is_recording():
    voice, lines = listen([{"type": "command", "name": "send_clip", "request_id": "abc1", "seconds": 1}])
    assert {"command": "sign", "state": "recording"} in lines
    sent = []
    voice.body.proc = FakeProc()
    voice.body._enqueue = lambda line: sent.append(json.loads(line))
    voice.clip.post = lambda *_: None
    for _ in range(voice.clip.wanted):
        voice.clip.block(b"\0\0")
    assert sent == [{"command": "sign", "state": None}]


def test_plan_p81_the_body_helper_takes_the_sign_line(monkeypatch):
    monkeypatch.setattr(home_body, "_sign_until", -math.inf)
    run_main(monkeypatch, [json.dumps({"command": "sign", "state": "recording"})], {})
    assert wait_for(lambda: home_body._sign_until > time.monotonic())


def test_plan_p81_recording_sets_an_antenna_pose_and_lets_go(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(home_body.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(home_body, "_sign_until", -math.inf)
    idle = home_body.idle_at(Move, pose, 0.0, 0.0)()
    before = run(idle, 0.0, 6.0)[-1][1]

    def play(start, seconds):
        out = []
        for i in range(int(seconds / 0.02)):
            now[0] += 0.02
            out.append(idle.evaluate(start + i * 0.02)[1])
        return out

    home_body.show_sign("recording")
    during = play(6.0, 2.0)
    want = np.array([-math.radians(30), math.radians(30)])      # right, left: both out
    assert np.abs(during[-1] - want).max() < 0.02
    assert max(np.abs(b - a).max() for a, b in zip([before] + during, during)) < 0.05      # no jump
    home_body.show_sign(None)
    assert np.abs(play(8.0, 2.0)[-1] - before).max() < 0.25
    home_body.show_sign("recording")                              # a lost "clear" never leaves them out
    now[0] += home_body.SIGN_MAX_S + 0.1
    assert np.abs(play(10.0, 2.0)[-1] - want).max() > 0.2
