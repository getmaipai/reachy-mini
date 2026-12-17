"""The Home page: the shared robot card (``maipai_bot_host.home_page``) with this robot's picture and data, and the live view on ``/control``."""

from __future__ import annotations

from types import SimpleNamespace

from maipai_body import reachy_dashboard as dash
from maipai_body.reachy_dashboard import pages, robot_agent


class Handler:
    def __init__(self, admin=True, kit=None, connected=True):
        self.admin, self.sent, self.status = admin, None, None
        self.server = SimpleNamespace(
            extras={"robot_agent": kit or robot_agent.FakeAgentRobot(), "brain_switch": None},
            client=SimpleNamespace(connected=connected),
        )

    def _local_admin(self):
        return self.admin

    def _send(self, status, body, content_type):
        self.status, self.sent = status, body

    def _json(self, status, payload):
        self.status, self.sent = status, payload

    def _error(self, status, message):
        self.status, self.sent = status, message


def test_home_is_the_shared_robot_card_with_this_robots_picture():
    html = pages.body_page().decode()
    assert "/api/home" in html and 'class="reachy-picture"' in html and "data-nav=" in html
    assert 'id="telemetry"' not in html


def test_the_live_view_and_controls_moved_to_control():
    handler = Handler()
    assert dash._get_route(handler, "/control") is True
    html = handler.sent.decode()
    assert 'id="telemetry"' in html and 'id="buttons"' in html and "/static/dashboard.js" in html


def test_home_data_for_the_local_admin():
    handler = Handler()
    assert dash._get_route(handler, "/api/home") is True
    data = handler.sent
    assert data["name"] == "Reachy Mini" and data["online"] is True
    assert "Mode: MaiPai Agent" in data["status"] and "Volume setting 100%" in data["status"]
    assert data["actions"] == []  # the sidebar is the one way to another page
    assert [(s["label"], s["done"]) for s in data["steps"]] == [
        ("Connect your robot (Robot page)", True), ("Start the MaiPai Agent (Robot page)", True), ("Choose how it answers (Robot page)", True),
    ]
    assert all(not s["href"] for s in data["steps"])


def test_stock_mode_leaves_choosing_an_ai_open():
    kit = robot_agent.FakeAgentRobot()
    kit.set_mode("stock")
    handler = Handler(kit=kit)
    dash._get_route(handler, "/api/home")
    assert handler.sent["steps"][-1] == {"label": "Choose how it answers (Robot page)", "href": "", "done": False}
    assert "Mode: Stock" in handler.sent["status"]


def test_an_unreachable_robot_is_offline_with_the_reason():
    class Away(robot_agent.FakeAgentRobot):
        def status(self):
            return {"reachable": False, "mode": "", "running": False, "modes": [], "settings": {},
                    "error": "The robot did not answer. Turn it on, then reload."}

    handler = Handler(kit=Away())
    dash._get_route(handler, "/api/home")
    assert handler.sent["online"] is False
    assert handler.sent["help"] == "The robot did not answer. Turn it on, then reload."
    assert handler.sent["status"] == []
    assert [s["done"] for s in handler.sent["steps"]] == [False, False, False]


def test_another_computer_sees_the_card_without_robot_settings():
    class Untouched(robot_agent.FakeAgentRobot):
        def status(self):
            raise AssertionError("another computer must not reach the robot over SSH")

    handler = Handler(admin=False, kit=Untouched(), connected=False)
    dash._get_route(handler, "/api/home")
    assert handler.sent == {
        "name": "Reachy Mini", "online": False, "status": [], "steps": [],
        "actions": [],
    }


def test_each_page_lights_its_own_sidebar_item_and_home_is_the_root():
    expect = [(pages.body_page(), "home"), (pages.control_page(), "control"), (pages.robot_page(), "robot"), (pages.brain_page(), "ai")]
    for page, item in expect:
        html = page.decode("utf-8")
        assert f'data-nav="{item}" aria-current="page"' in html and html.count('aria-current="page"') == 1
        assert '<a href="/" data-nav="home"' in html and 'class="brand" href="/"' in html and "/settings#" not in html


def _brain(kit):
    handler = Handler(kit=kit)
    dash._get_route(handler, "/api/home")
    return handler.sent["brain"]


def test_the_home_data_names_the_kits_real_brain_for_each_mode():
    for mode, label in (("stock", "Stock"), ("agent", "MaiPai Agent"), ("home", "MaiPai Home")):
        kit = robot_agent.FakeAgentRobot()
        kit.set_mode(mode)
        brain = _brain(kit)
        assert (brain["mode"], brain["label"]) == (mode, label)


def test_an_unreachable_robot_says_so_instead_of_guessing_a_brain():
    class Away(robot_agent.FakeAgentRobot):
        def status(self):
            return {"reachable": False, "mode": "", "running": False, "modes": [], "settings": {}, "error": "x"}

    brain = _brain(Away())
    assert (brain["mode"], brain["label"], brain["card"]) == ("", "Robot not reachable", None)


def test_the_ai_and_voice_rows_read_the_kit_mode_not_mini_ai():
    from maipai_body import settings_ui_p_ai, settings_ui_p_voice

    for js in (settings_ui_p_ai.JS, settings_ui_p_voice.JS):
        assert "XLOAD.kit" in js or "x:['kit']" in js
    assert "MaiPai Mini AI" not in settings_ui_p_ai.JS.split("id:'ai'")[1].split("\n")[0]
    assert "b.mode==='local'?T('MaiPai Mini AI')" not in settings_ui_p_voice.JS


def test_the_kit_status_is_read_once_in_a_few_seconds():
    calls = []

    def runner(command, stdin=None):
        calls.append(command)
        return 0, "AGENT_BRAIN_MODE=home\n", ""

    kit = robot_agent.AgentRobot("192.0.2.10", runner=runner)
    kit.status()
    first = len(calls)
    kit.status()
    assert len(calls) == first
    kit.set_mode("home")
    kit.status()
    assert len(calls) > first


def test_the_ai_page_marks_the_kits_mode_in_use_through_the_shared_seam():
    from maipai_body import settings_ui_p_ai

    js = settings_ui_p_ai.JS
    assert "BRAIN_NOW=async()=>" in js
    assert "'/api/home'" in js
    # stock and home are paths of the page; agent is none of them, so nothing is marked and its name shows instead
    assert "stock:'stock'" in js and "home:'home'" in js
    assert "Now running" in js
