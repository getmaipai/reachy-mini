"""The head walked to 170 degrees because the voice reading followed it. Rules: in front is enough, a following reading is ignored,
no voice-only turn past 90 degrees, and no readings from the robot's own noise."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import home_client  # noqa: E402


class Sink:
    def write(self, data):
        pass

    def flush(self):
        pass


class FakeProc:
    stdin = Sink()

    def poll(self):
        return None


def new_body():
    body = home_client.BodyFeatures(enabled=True)
    body.proc = FakeProc()
    return body


def turns(body):
    out = []
    while not body.lines.empty():
        line = json.loads(body.lines.get_nowait())
        if line.get("command") == "turn_to":
            out.append(line)
    return out


def doa_for(target_deg, head_deg):
    """The daemon reading that makes head_target_deg return target_deg when the head points at head_deg."""
    return {"angle": math.pi / 2 - math.radians(target_deg - head_deg), "speech_detected": True}


def poll(body, now, target, head, mic=True):
    full = {"head_pose": {"yaw": math.radians(head)}}
    body.on_poll(now, doa_for(target, head), full, mic, False)


def walk(offset, start=4.0, steps=10, seconds=9.6):
    """The incident: the reading sits `offset` degrees to one side of wherever the head points, at each step the head moves there."""
    body = new_body()
    head, now, sent = start, 100.0, []
    for _ in range(steps):
        for i in range(8):                                      # about two seconds of readings, each a little different
            poll(body, now + i * 0.25, head + offset + (i % 3) * 0.5, head)
        now += seconds
        sent += turns(body)
        if sent:
            head = max(-170.0, min(170.0, sent[-1]["yaw"]))
            sent = sent[-1:]
    return sent, head, body


def test_a_reading_in_front_enough_never_turns_the_head():
    sent, head, _ = walk(14.0)
    assert head == 4.0 and sent == []                           # 14 degrees off the heading: already in front enough


def test_a_reading_that_follows_the_head_turns_it_at_most_twice_then_is_ignored(capsys):
    body = new_body()
    head, now, count = 0.0, 100.0, 0
    for _ in range(12):                                         # a reading 35 degrees ahead of the head every time
        for i in range(8):
            poll(body, now + i * 0.25, head + 35.0 + (i % 3) * 0.5, head)
        now += 10.0
        sent = turns(body)
        count += len(sent)
        if sent:
            head = sent[-1]["yaw"]
    assert count <= 2
    assert "turn: ignoring, reading follows the head" in capsys.readouterr().err
    assert abs(head) <= 90.0


def test_the_incident_sequence_gives_at_most_one_turn_then_silence():
    body = new_body()
    head, now, count = 4.0, 100.0, 0
    for target_head in (4, 10, 24, 39, 98, 113, 129, 147, 154, 163, 170):
        for i in range(8):
            poll(body, now + i * 0.25, head + 14.0, head)
        now += 9.6
        count += len(turns(body))
        head = float(target_head)                               # whatever moved it, the reading stays 14 degrees to one side
    assert count <= 1


def test_a_voice_reading_alone_never_turns_past_ninety():
    body = new_body()
    for i in range(8):
        poll(body, 100.0 + i * 0.25, 150.0, 0.0)               # three readings would do; the target is behind
    sent = turns(body)
    assert sent and abs(sent[0]["yaw"]) <= 90.0


def test_a_clear_speaker_behind_may_be_turned_to():
    body = new_body()
    body.head_deg = 0.0
    for i in range(6):
        body.note_direction(100.0 + i * 0.1, 150.0)            # five or more agreeing, steady, not following anything
    body.turn_early(100.6)
    sent = turns(body)
    assert sent and sent[0].get("clear") and sent[0]["yaw"] > 90.0


def test_readings_are_ignored_while_the_head_moves_and_for_half_a_second_after():
    body = new_body()
    poll(body, 100.0, 0.0, 0.0)
    poll(body, 100.25, 30.0, 20.0)                              # the head moved 20 degrees since the last poll: motors are noisy
    poll(body, 100.5, 30.0, 20.0)
    assert len(body.turn_samples) == 1                          # only the first reading counted
    poll(body, 101.0, 30.0, 20.0)
    assert len(body.turn_samples) == 2                          # half a second after it stopped, readings count again


def test_readings_are_ignored_while_the_robot_talks_and_for_half_a_second_after():
    body = new_body()
    full = {"head_pose": {"yaw": 0.0}}
    body.on_poll(100.0, doa_for(40.0, 0.0), full, True, True)   # own voice
    body.on_poll(100.3, doa_for(40.0, 0.0), full, True, False)
    assert body.turn_samples == []
    body.on_poll(100.8, doa_for(40.0, 0.0), full, True, False)
    assert len(body.turn_samples) == 1
