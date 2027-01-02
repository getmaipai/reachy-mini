"""The wake word heard during a quiet wake is a real wake, so the listening signs come on at once. On 2027-01-02 the kit logged
"it is a real wake", lifted the head, and showed no pose and no cyan eyes until Home had answered 15 s later."""
import time

import home_client
from test_soft_word_keeps_hearing import quiet_open


def test_the_kit_tells_the_voice_client_the_quiet_wake_was_confirmed(monkeypatch):
    comp, _, _ = quiet_open(monkeypatch)
    told = []
    comp.home.confirmed = lambda bearing=None: told.append("confirmed")
    comp.soft_until = time.monotonic() + 5
    comp.wake_q.put("WAKE 0.80")
    comp.tick(100.0, False, True, True)
    assert told == ["confirmed"]


class Body:
    def __init__(self):
        self.quiet_wake, self.home_listening, self.posed = True, False, []

    def listen_pose(self, on, why):
        self.posed.append((on, why))


class Voice:
    def __init__(self):
        self.body, self.engagement, self.woke = Body(), object(), "soft_word"


def test_a_confirmed_quiet_wake_shows_the_listening_signs_and_home_can_no_longer_drop_it():
    voice = Voice()
    home_client.confirm_wake(voice)
    assert voice.body.posed and voice.body.posed[0][0] is True          # pose and cyan eyes, through the one place that shows them
    assert voice.body.quiet_wake is False and voice.body.home_listening is True
    assert voice.engagement is None                                    # Home's "not for the robot" no longer sends it to sleep
    assert voice.woke == "wake_word"
