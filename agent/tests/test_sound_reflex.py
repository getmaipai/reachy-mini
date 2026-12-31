"""A clap, a bark or a door: the antennas answer at once, on the robot. The head and body are for speech (and for a sound Home names)."""
import math

import home_client


class Body(home_client.BodyFeatures):
    def __init__(self):
        super().__init__(enabled=True)
        self.sent = []

    def command(self, item):
        self.sent.append(item)
        return True

    def send_turn(self, target, now, clear=False):       # the turn the body helper gets: head and body together (speech only now)
        self.sent.append({"command": "turn_to", "yaw": target, "clear": clear})


def full(yaw_deg=0.0):
    return {"head_pose": {"yaw": math.radians(yaw_deg), "pitch": 0.0, "roll": 0.0}}


def doa(angle, speech=False):
    return {"angle": angle, "speech_detected": speech}


LEFT = math.radians(20)      # 0 is the robot's left, pi/2 straight ahead


def test_a_clap_moves_the_antennas_once():
    body = Body()
    body.on_poll(10.0, doa(LEFT), full(), False, False, loud=True)
    assert body.sent == [{"command": "noise"}]
    body.on_poll(10.2, doa(LEFT), full(), False, False, loud=True)         # the same sound still ringing
    body.on_poll(12.0, doa(LEFT), full(), False, False, loud=True)         # another within the gap
    assert len(body.sent) == 1
    assert body.recent_direction(10.2) is not None                          # where it came from is kept, the head stays


def test_a_second_clap_after_the_gap_moves_them_again():
    body = Body()
    body.on_poll(10.0, doa(LEFT), full(), False, False, loud=True)
    body.on_poll(11.0, doa(LEFT), full(), False, False, loud=False)
    body.on_poll(10.0 + home_client.SOUND_REFLEX_GAP_S + 0.5, doa(LEFT + 0.02), full(), False, False, loud=True)
    assert len(body.sent) == 2


def test_quiet_moves_nothing():
    body = Body()
    body.on_poll(10.0, doa(LEFT), full(), False, False, loud=False)
    assert body.sent == []


def test_the_robots_own_voice_and_motors_are_not_a_sound():
    body = Body()
    body.on_poll(10.0, doa(LEFT), full(), False, True, loud=True)          # the robot is speaking
    assert body.sent == []
    body = Body()
    body.on_poll(10.0, doa(LEFT), full(0.0), False, False, loud=False)
    body.on_poll(10.1, doa(LEFT), full(40.0), False, False, loud=True)     # the head is moving: motor noise
    assert body.sent == []


def test_speech_is_left_to_the_voice_turn_not_the_reflex():
    body = Body()
    body.on_poll(10.0, doa(LEFT, speech=True), full(), True, False, loud=True)
    assert [c for c in body.sent if c["command"] == "turn_to"] == []


def test_a_held_bearing_is_not_a_direction():
    body = Body()
    body.on_poll(1.0, doa(LEFT), full(), False, False, loud=False)          # the sensor shows an old angle
    body.on_poll(30.0, doa(LEFT), full(), False, False, loud=True)          # a sound, but the angle never updated
    assert body.sent == [{"command": "noise"}]                              # the sound is real, the direction is not
    assert body.recent_direction(30.0) is None
