"""The Robot page: its routes, who may use them, and the brain page switching agent mode with it."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from maipai_body import reachy_dashboard as dash
from maipai_body.reachy_dashboard import pages, robot_agent


class Handler:
    def __init__(self, admin=True, kit=None, switch=None):
        self.admin, self.sent, self.status = admin, None, None
        self.server = SimpleNamespace(extras={"robot_agent": kit or robot_agent.FakeAgentRobot(), "brain_switch": switch})

    def _local_admin(self):
        return self.admin

    def _send(self, status, body, content_type):
        self.status, self.sent = status, body

    def _json(self, status, payload):
        self.status, self.sent = status, payload

    def _error(self, status, message):
        self.status, self.sent = status, message


def test_robot_page_is_served_in_the_shared_layout():
    handler = Handler()
    assert dash._get_route(handler, "/robot") is True
    html = handler.sent.decode()
    assert "/api/robot" in html and "data-nav=" in html


def test_the_live_view_reaches_the_robot_page_and_not_the_local_brain_page():
    html = pages.control_page().decode()
    assert 'href="/robot"' in html and 'href="/brain"' not in html


def test_status_save_and_mode_work_for_the_local_admin():
    kit = robot_agent.FakeAgentRobot()
    handler = Handler(kit=kit)
    assert dash._get_route(handler, "/api/robot") is True
    assert handler.sent["mode"] == "agent"
    dash._post_route(handler, "/api/robot/settings", {"AGENT_VOLUME": 70})
    assert handler.sent["ok"] is True
    assert kit.status()["settings"]["AGENT_VOLUME"] == 70
    dash._post_route(handler, "/api/robot/mode", {"mode": "stock"})
    assert handler.sent["ok"] is True
    assert kit.status()["mode"] == "stock"


@pytest.mark.parametrize("path,body", [
    ("/api/robot", None), ("/api/robot/settings", {"AGENT_VOLUME": 1}), ("/api/robot/mode", {"mode": "stock"}),
    ("/api/brain/switch", {"brain": "stock"}),
])
def test_only_the_local_admin_may_read_or_change_the_robot(path, body):
    handler = Handler(admin=False)
    handled = dash._get_route(handler, path) if body is None else dash._post_route(handler, path, body)
    assert handled is True and handler.status == 403


def test_the_brain_switch_changes_agent_mode_on_the_robot():
    kit = robot_agent.FakeAgentRobot()
    args = SimpleNamespace(daemon_host="reachy-mini.local", fake=True)
    switch = dash._brain_switch(args, kit)
    assert switch.switch("stock")["ok"] is True
    assert kit.status()["mode"] == "stock"
    assert switch.switch("mini")["ok"] is True
    assert kit.status()["mode"] == "agent"


def test_a_failed_mode_change_is_reported_not_hidden():
    class Broken(robot_agent.FakeAgentRobot):
        def set_mode(self, mode):
            return {"ok": False, "message": "The robot did not answer."}

    args = SimpleNamespace(daemon_host="reachy-mini.local", fake=True)
    result = dash._brain_switch(args, Broken()).switch("stock")
    assert result["ok"] is False
