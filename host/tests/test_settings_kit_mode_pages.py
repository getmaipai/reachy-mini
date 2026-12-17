"""The Voice, AI and System pages describe the robot's real mode (the kit's ``brain`` in ``/api/home``), never the MaiPai Local host that is not available yet."""

from __future__ import annotations

from types import SimpleNamespace

from maipai_body import reachy_dashboard as dash
from maipai_body import settings_table, settings_ui_p_ai, settings_ui_p_voice
from maipai_body.reachy_dashboard import robot_agent

AI, VOICE = settings_ui_p_ai.JS, settings_ui_p_voice.JS


class Handler:
    def __init__(self, kit):
        self.sent = None
        self.server = SimpleNamespace(extras={"robot_agent": kit, "brain_switch": None}, client=SimpleNamespace(connected=True))

    def _local_admin(self):
        return True

    def _json(self, status, payload):
        self.sent = payload

    def _error(self, status, message):
        self.sent = message


def _card(mode):
    kit = robot_agent.FakeAgentRobot()
    kit.set_mode(mode)
    handler = Handler(kit)
    dash._get_route(handler, "/api/home")
    return handler.sent["brain"]["card"]


def test_every_mode_has_one_plain_card_saying_where_voice_and_wake_word_come_from():
    home, stock, spark = _card("home"), _card("stock"), _card("spark")
    assert "MaiPai Home" in home["voice"] and "set in MaiPai Home" in home["voice"]
    assert "Pollen" in stock["voice"] and "Pollen" in spark["voice"]
    for card in (home, stock, spark):
        assert "Hey Reachy" in card["wake"] and card["ai"]
        assert "Mini AI" not in str(card) and "download" not in str(card).lower()


def test_an_unreachable_robot_has_no_card():
    class Away(robot_agent.FakeAgentRobot):
        def status(self):
            return {"reachable": False, "mode": "", "running": False, "modes": [], "settings": {}, "error": "x"}

    handler = Handler(Away())
    dash._get_route(handler, "/api/home")
    assert handler.sent["brain"] == {"mode": "", "label": "Robot not reachable", "card": None}


def test_the_voice_page_shows_the_card_and_no_local_voice_list_or_wake_word_package():
    page = VOICE.split("PAGE2.voice=")[1].split("\n/* the wake word maker")[0]
    assert "kitCard(" in page
    assert "voiceBlock()" not in page and "pkgLock" not in page


def test_the_ai_page_shows_the_card_not_the_mini_ai_panel():
    page = AI.split("PAGE2.ai=")[1].split("\n")[0:6]
    assert "kitCard(" in "".join(page) and "aiPage(" not in "".join(page)


def test_search_hits_for_voice_and_wake_word_follow_the_mode():
    row = VOICE.split("SET.push({id:'wakeword'")[1].split("\n")[0]
    assert "pkgLock" not in row and "x:['kit']" in row


def test_local_only_rows_are_gone_from_the_front_pages():
    assert settings_table.FRONT["ai"]["rows"] == []
    assert "keeprunning" not in settings_table.FRONT["system"]["rows"]


def test_the_home_steps_name_the_robot_page():
    handler = Handler(robot_agent.FakeAgentRobot())
    dash._get_route(handler, "/api/home")
    assert handler.sent["steps"][-1]["label"] == "Choose how it answers (Robot page)"
