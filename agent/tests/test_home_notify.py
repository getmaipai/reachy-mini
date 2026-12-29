"""A notice Home sends down the channel: plain text wakes a conversation so Home can say it; "waiting" (a private notice) wakes nothing."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import agent_service  # noqa: E402


class Home:
    active = False

    def __init__(self):
        self.woke = 0

    def wake(self, since=None, bearing=None):
        self.woke += 1


def companion():
    c = agent_service.Companion.__new__(agent_service.Companion)
    c.home, c.handling, c.app_running, c.last_talk, c.stopped = Home(), None, False, 0, 0
    c.stop_listener = lambda: setattr(c, "stopped", c.stopped + 1)
    return c


def test_a_notice_with_its_text_wakes_a_conversation():
    c = companion()
    c.home_command("notify", {"notification_id": "n1", "text": "Dinner is ready."})
    assert c.home.woke == 1 and c.app_running


def test_a_private_notice_that_only_says_waiting_wakes_nothing():
    c = companion()
    c.home_command("notify", {"notification_id": "n1", "person_id": "p1", "form": "waiting"})
    assert c.home.woke == 0 and not c.app_running


def test_an_offer_still_wakes_and_other_commands_do_not():
    c = companion()
    c.home_command("offer", {"offer_id": "o1"})
    assert c.home.woke == 1
    c.home_command("time", {})
    assert c.home.woke == 1
