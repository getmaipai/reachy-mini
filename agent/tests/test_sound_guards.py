"""Readings the direction sensor gives that are not a direction: the ends of its range, and a value it is stuck on."""
import math

import pytest

import home_client


class Body(home_client.BodyFeatures):
    def __init__(self):
        super().__init__(enabled=True)
        self.sent = []

    def command(self, item):
        self.sent.append(item)
        return True

    def send_turn(self, target, now, clear=False, lock=False):
        self.sent.append({"command": "turn_to", "yaw": target})


def full(yaw_deg=0.0):
    return {"head_pose": {"yaw": math.radians(yaw_deg), "pitch": 0.0, "roll": 0.0}}


def doa(angle, speech=True):
    return {"angle": angle, "speech_detected": speech}


@pytest.mark.parametrize("angle", [0.0, 0.01, math.pi - 0.01, math.pi])
def test_plan_p6_a_reading_at_the_end_of_the_range_gives_no_target(angle):
    body = Body()
    for i in range(6):
        body.on_poll(10.0 + i * 0.2, doa(angle), full(), False, False, loud=True)
    assert [c for c in body.sent if c["command"] != "noise"] == []
    assert body.recent_direction(11.0) is None
    assert home_client.room_direction(doa(angle), full()) is None


def test_plan_p7_an_angle_unchanged_past_the_limit_is_not_a_direction():
    body = Body()
    body.on_poll(10.0, doa(0.4, speech=False), full(), False, False)
    body.on_poll(19.0, doa(0.4), full(), False, False, loud=True)
    body.on_poll(19.2, doa(0.4), full(), False, False, loud=True)
    body.on_poll(19.4, doa(0.4), full(), False, False, loud=True)
    assert [c for c in body.sent if c["command"] != "noise"] == []
    assert body.recent_direction(19.4) is None
    assert not body.bearing_live(19.4)          # what the loop asks before it sends Home a direction
    body.on_poll(22.0, doa(0.45), full(), False, False)
    assert body.bearing_live(22.0)
    assert body.recent_direction(22.0) is not None


@pytest.mark.parametrize("part", ["body", "pitch", "roll"])
def test_plan_p5_any_part_of_the_body_that_moves_masks_the_sound_direction(part):
    """A body turn or a nod is motor noise as much as a head turn is."""
    body = Body()
    for i in range(8):
        moved = math.radians(3.0 * i)
        state = full()
        state["body_yaw"] = moved if part == "body" else 0.0
        if part != "body":
            state["head_pose"][part] = moved
        body.on_poll(10.0 + i * 0.2, doa(0.5 + i * 0.01), state, False, False, loud=True)
    assert body.sent[1:] == []                      # nothing but, at most, what the first still reading asked for
    assert body.recent_direction(11.4, 1.0) is None
