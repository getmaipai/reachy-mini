"""A side that keeps making the same noise stops drawing the antennas (commons presence/habituation.SoundHabituation)."""
from test_sound_reflex import LEFT, Body, doa, full

import home_client


def clap(body, at, angle=LEFT, impulse=False):
    body.on_poll(at, doa(angle), full(), False, False, loud=True, impulse=impulse)
    body.on_poll(at + 1.0, doa(angle), full(), False, False, loud=False)


def noises(body):
    return body.sent.count({"command": "noise"})


def test_the_fourth_noise_from_one_side_is_ignored():
    body = Body()
    step = home_client.SOUND_REFLEX_GAP_S + 5.0
    for n in range(5):
        clap(body, 10.0 + n * step, angle=LEFT + n * 0.001)
    assert noises(body) == 3


def test_an_ignored_side_stays_ignored_when_the_sound_ends_suddenly():
    body = Body()
    step = home_client.SOUND_REFLEX_GAP_S + 5.0
    for n in range(5):
        clap(body, 10.0 + n * step, angle=LEFT + n * 0.001, impulse=True)
    assert noises(body) == 3


def test_another_side_is_still_news():
    body = Body()
    step = home_client.SOUND_REFLEX_GAP_S + 5.0
    for n in range(4):
        clap(body, 10.0 + n * step, angle=LEFT + n * 0.001)
    clap(body, 10.0 + 4 * step, angle=LEFT + 2.0)
    assert noises(body) == 4
