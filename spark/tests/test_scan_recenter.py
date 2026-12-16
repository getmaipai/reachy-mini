"""A voice with no face in view and weak direction readings starts one slow sweep; a long idle recenters the head."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import home_body  # noqa: E402
import home_client  # noqa: E402
import motion_gate  # noqa: E402


def plan(search):
    steps = []
    while True:
        step = search.next(None)
        if step is None:
            return steps
        steps.append(step)


def test_no_face_and_weak_readings_plan_one_slow_sweep():
    search = home_body.Search()
    message = search.begin(10.0, 100.0, None, "readings weak")
    assert message == "turn: scanning, no face, readings weak"
    steps = plan(search)
    yaws = [s[0] for s in steps]
    assert max(abs(y) for y in yaws) <= motion_gate.YAW_LIMIT_DEG
    assert max(abs(y) for y in yaws) >= 85.0                      # it does go far enough round to find someone behind
    assert yaws[-1] == 0.0                                          # and comes back to the middle
    assert all(abs(b - a) <= home_body.SWEEP_SEGMENT_DEG + 1 for a, b in zip(yaws[:-1], yaws[1:-1]))   # the arc: one eased move per segment, none a swing
    assert home_body.SCAN_DEG_PER_S <= motion_gate.MAX_DEG_PER_S    # the speed is the gate's


def test_a_face_stops_the_sweep():
    search = home_body.Search()
    search.begin(0.0, 100.0, None, "readings weak")
    assert search.next(None) is not None
    assert search.next((0.1, 0.0)) is None                          # a face is seen: nothing left to try
    assert search.steps == []


def test_one_sweep_per_fifteen_seconds_and_never_with_a_face():
    search = home_body.Search()
    assert search.begin(0.0, 100.0, (0.0, 0.0), "readings weak") is None   # a face is in view
    assert search.begin(0.0, 100.0, None, "readings weak") is not None
    plan(search)
    assert search.begin(0.0, 150.0, None, "readings weak") is None        # too soon
    assert search.begin(0.0, 160.5, None, "readings weak") is not None


def test_the_sweep_starts_toward_the_heard_side():
    search = home_body.Search()
    search.begin(-45.0, 100.0, None, "readings weak")
    assert [s[0] for s in plan(search)][:3] == [-45.0, -90.0, -45.0]


def test_idle_recenter_after_twenty_quiet_seconds_once():
    center = home_body.Recenter(start=0.0)
    assert center.update(10.0, None, (50.0, -10.0), False) is None
    message_goal = center.update(21.0, None, (50.0, -10.0), False)
    assert message_goal == (0.0, home_body.HOME_PITCH_DEG)
    assert center.update(60.0, None, (0.0, home_body.HOME_PITCH_DEG), False) is None   # already neutral, never again
    assert center.update(90.0, None, (50.0, -10.0), False) is None  # and not repeated for the same quiet spell


def test_a_face_or_a_command_or_a_busy_head_resets_the_idle_clock():
    center = home_body.Recenter(start=0.0)
    center.update(15.0, (0.0, 0.0), (50.0, 0.0), False)            # a face at 15 s
    assert center.update(30.0, None, (50.0, 0.0), False) is None
    center.activity(30.0)                                           # Home said something
    assert center.update(45.0, None, (50.0, 0.0), False) is None
    assert center.update(51.0, None, (50.0, 0.0), True) is None     # busy moving: wait
    assert center.update(52.0, None, (50.0, 0.0), False) == (0.0, home_body.HOME_PITCH_DEG)


class Sink:
    def write(self, data):
        pass

    def flush(self):
        pass


class FakeProc:
    stdin = Sink()

    def poll(self):
        return None


def lines(body):
    out = []
    while not body.lines.empty():
        out.append(json.loads(body.lines.get_nowait()))
    return out


def test_thinking_with_no_direction_asks_for_one_scan():
    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    body.state("thinking", now=100.0)
    assert {"command": "scan"} in lines(body)
    body.state("thinking", now=150.0)
    assert {"command": "scan"} not in lines(body)                   # once per 60 s
    body.state("thinking", now=161.0)
    assert {"command": "scan"} in lines(body)


def test_thinking_with_a_clear_direction_does_not_scan():
    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    for i in range(3):
        body.note_direction(99.5 + i * 0.1, 30.0)
    body.state("thinking", now=100.0)
    assert {"command": "scan"} not in lines(body)
