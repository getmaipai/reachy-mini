"""Direction readings from Reachy's microphone must exclude its antenna motors."""
import math

import pytest

import home_client


def state(antennas):
    return {"head_pose": {"yaw": 0.0}, "antennas_position": antennas}


@pytest.mark.parametrize("speech", [False, True])
@pytest.mark.parametrize("joint", [0, 1])
def test_plan_p8_antenna_motion_excludes_sound_bearings(speech, joint):
    body = home_client.BodyFeatures(enabled=False)
    sent = []
    body.command = lambda item: sent.append(item)
    body.send_turn = lambda *args, **kwargs: sent.append({"command": "turn_to"})
    body.on_poll(10.0, {"angle": 1.0, "speech_detected": False}, state([0.0, 0.0]), False, False)
    for i in range(1, 8):
        antennas = [0.0, 0.0]
        antennas[joint] = math.radians(i * 4)
        body.on_poll(10.0 + i * 0.2, {"angle": 0.5 + i * 0.01, "speech_detected": speech},
                     state(antennas), speech, False, loud=True)
    assert body.turn_samples == []
    assert body.recent_direction(11.4) is None
    assert sent == []
    body.on_poll(11.6, {"angle": 0.7, "speech_detected": speech}, state(antennas), speech, False, loud=True)
    assert body.recent_direction(11.6) is None
    body.on_poll(14.0, {"angle": 0.8, "speech_detected": speech}, state(antennas), speech, False, loud=True)
    assert body.recent_direction(14.0) is not None


def test_plan_p8_the_idle_antenna_sway_does_not_blind_the_sensor():
    """Awake, the antennas never stop swaying (6 degrees at 0.2 Hz): that is not a move."""
    body = home_client.BodyFeatures(enabled=False)
    for i in range(25):
        now = 10.0 + i * 0.2
        sway = math.radians(6.0) * math.sin(2 * math.pi * 0.2 * now)
        body.on_poll(now, {"angle": 0.5 + i * 0.01, "speech_detected": True}, state([sway, -sway]), False, False)
    assert body.antenna_motion.until == 0.0
    assert body.last_target is not None          # the voice was still followed
