"""Two live runs on 138ec892 sent five turns in 12 s with reversals. Replay their person phases, worst case."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import home_client  # noqa: E402

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "person_phase_traces.json")


class Sink:
    def write(self, data):
        pass

    def flush(self):
        pass


class FakeProc:
    returncode = None
    stdin = Sink()

    def poll(self):
        return None


def drain(body):
    sent = []
    while not body.lines.empty():
        line = json.loads(body.lines.get_nowait())
        if line.get("command") == "turn_to":
            sent.append(line["yaw"])
    return sent


def replay(rows, mic_always=True):
    """Feed every row to the body as the direction loop would; Home says thinking 2 s after each turn."""
    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    start_yaw = __import__("math").degrees(rows[0]["head_yaw"])
    turns, think_at = [], None
    for row in rows:
        now = row["t"]
        doa = {"angle": row["angle"], "speech_detected": row["speech"]}
        full = {"head_pose": {"yaw": row["head_yaw"]}}
        body.on_poll(now, doa, full, mic_always, row["playing"])
        if think_at is not None and now >= think_at:
            body.state("listening", now=now)         # Home re-opens the turn on every utterance
            body.state("thinking", now=now)
            think_at = None
        for target in drain(body):
            turns.append((now, target))
            think_at = now + 2.0
    return start_yaw, turns


def reversals(start, turns):
    last, count, previous = start, 0, 0
    for _, target in turns:
        step = target - last
        if previous and step and (step > 0) != (previous > 0):
            count += 1
        if step:
            previous = step
        last = target
    return count


@pytest.mark.parametrize("run", ["run1", "run2"])
def test_person_phase_turns_at_most_twice_and_never_reverses(run):
    rows = json.load(open(FIXTURE))[run]
    start, turns = replay(rows)
    assert len(turns) <= 2, turns
    assert reversals(start, turns) == 0, turns
    assert all(b[0] - a[0] >= 4.0 for a, b in zip(turns, turns[1:])), turns


def test_a_held_angle_is_not_a_fresh_reading():
    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    full = {"head_pose": {"yaw": 0.0}}
    for i in range(12):                                # the daemon repeats one angle; only the mic says speech
        body.on_poll(10.0 + i * 0.25, {"angle": 1.0, "speech_detected": False}, full, True, False)
    assert len(body.turn_samples) <= 1
    assert drain(body) == []
    body.on_poll(14.0, {"angle": 1.1, "speech_detected": False}, full, True, False)   # a changed angle counts
    assert len(body.turn_samples) >= 1


def test_readings_spread_thirty_degrees_can_still_form_one_speaker_group():
    assert home_client.stable_target([(1.0, 10.0), (1.2, 34.0), (1.4, 40.0)], 1.4, max_age=1.0) == 34.0
    assert home_client.stable_target([(1.0, 10.0), (1.2, 45.0), (1.4, 80.0)], 1.4, max_age=1.0) is None


def test_minimum_gap_between_any_two_turns_and_thinking_after_early_turn():
    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    for i in range(4):
        body.note_direction(100.0 + i * 0.2, 40.0)
    body.turn_early(100.8)
    assert drain(body) == [40.0]
    for i in range(3):
        body.note_direction(102.0 + i * 0.2, 41.0)
    body.state("thinking", now=102.6)                 # an early turn went 1.8 s ago
    assert drain(body) == []


def test_a_continuing_speaker_can_be_followed_after_the_short_settle():
    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    body.send_turn(0.0, 100.0)
    drain(body)
    body.turned = True
    body.turning_until = 0.0
    for i, target in enumerate((34.0, 40.0, 38.0)):
        body.note_direction(104.0 + i * 0.2, target)
    body.turn_early(104.5)
    assert drain(body) == []                                    # under the rearm and minimum-turn gap
    for i, target in enumerate((34.0, 40.0, 38.0)):
        body.note_direction(105.1 + i * 0.2, target)
    body.turn_early(105.5)
    assert drain(body) == [pytest.approx(38.0)]


def test_silence_rearms_not_every_listening():
    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    for i in range(4):
        body.note_direction(100.0 + i * 0.2, 40.0)
    body.turn_early(100.8)
    body.state("listening", now=101.0)
    assert body.turned is True


def test_reversal_needs_a_far_and_well_agreed_target():
    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    body.send_turn(20.0, 100.0)
    body.send_turn(60.0, 105.0)
    drain(body)
    for i in range(3):
        body.note_direction(106.0 + i * 0.2, 30.0)    # back toward where it came from, only 30 degrees away
    body.turned = False
    body.turn_early(106.6)
    assert drain(body) == []
