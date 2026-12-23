"""Ultrasonic commands: every microphone path the robot listens on captures at 16 kHz, so nothing above 8 kHz reaches
the wake word or the speech path. This pins the capture rate. It does not measure the sound card's own filter."""
import re

import home_client

WAKE_LISTENER = open(__file__.replace("tests/test_mic_band_limit.py", "wake_listener.py")).read()


def rate_of(command):
    return int(re.search(r"-r\s+(\d+)", command).group(1))


def test_the_home_voice_capture_is_16_khz():
    assert rate_of(home_client.CAPTURE) == 16000


def test_the_wake_listener_capture_is_16_khz():
    assert '"-r", "16000"' in WAKE_LISTENER


def test_sixteen_khz_cannot_carry_a_30_khz_carrier():
    assert home_client.RATE / 2 < 20000 < 30000
