"""The robot tells Home where the wake word was said, so Home gives the floor to that place and not to a television."""
import math

import home_client


def test_a_wake_word_with_a_bearing_sends_it_in_the_frame_of_a_direction_message():
    # straight ahead of a level head: the chip reads pi/2 there, and room_direction gives the same number
    assert home_client.wake_hello("wake_word", 0.0) == {"woke": "wake_word", "wake_rad": math.pi / 2}
    left = home_client.wake_hello("wake_word", 30.0)["wake_rad"]
    assert math.isclose(left, math.radians(60))
    doa, full = {"angle": math.radians(60), "speech_detected": True}, {"head_pose": {"yaw": 0.0}}
    assert math.isclose(left, home_client.room_direction(doa, full))


def test_the_value_always_fits_the_range_home_accepts():
    for deg in (-180, -135, -91, 135, 180):
        assert 0 <= home_client.wake_hello("wake_word", deg)["wake_rad"] <= 2 * math.pi


def test_no_bearing_or_another_kind_of_wake_sends_no_direction():
    assert home_client.wake_hello("wake_word", None) == {"woke": "wake_word"}
    assert home_client.wake_hello("antenna", 10.0) == {"woke": "antenna"}
    assert home_client.wake_hello("soft_word", 10.0) == {"woke": "soft_word"}
    assert home_client.wake_hello(None, 10.0) is None
