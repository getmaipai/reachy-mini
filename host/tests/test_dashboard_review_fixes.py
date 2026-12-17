"""Fixes from the full dashboard review (docs/design/dashboard-review-2026-12-16.md): each line there has its test here."""

from __future__ import annotations

from types import SimpleNamespace

from maipai_body import reachy_dashboard as dash
from maipai_body import settings_ui_p_ai, settings_ui_p_voice
from maipai_body.reachy_dashboard import pages, robot_agent, wiring
from maipai_body.settings_page import SettingsBackend

STATIC = pages.STATIC_DIR


class Handler:
    def __init__(self, kit=None):
        self.sent = None
        self.server = SimpleNamespace(extras={"robot_agent": kit or robot_agent.FakeAgentRobot(), "brain_switch": None}, client=SimpleNamespace(connected=True))

    def _local_admin(self):
        return True

    def _send(self, status, body, content_type):
        self.sent = body

    def _json(self, status, payload):
        self.sent = payload

    def _error(self, status, message):
        self.sent = message


def _wired(service=True):
    backend = SettingsBackend(host_address="127.0.0.1:8652", language="en")
    wiring.wire_settings_backend(backend, robot=lambda: {"id": "reachy-mini", "name": "Reachy Mini", "body": "reachy_mini", "connected": True}, connected=lambda: True, seen=lambda: None, lan=False, port=8652, service=service)
    return backend


def test_r01_the_settings_home_card_knows_the_robot_is_connected():
    assert _wired().robot()["connected"] is True


def test_r02_the_dashboard_does_not_offer_to_install_the_local_host_as_a_service():
    assert _wired(service=False).service_state() == {"can_install": False}


def test_r03_the_brain_address_shows_the_robot_page_not_the_empty_local_brain_page():
    handler = Handler()
    assert dash._get_route(handler, "/brain") is True
    assert b"Robot settings" in handler.sent and b"Choose a brain" not in handler.sent


def test_r04_control_has_a_plain_title_and_no_link_to_the_local_brain_page():
    html = (STATIC / "dashboard.html").read_text()
    assert "<h1>Move and watch" in html and "/brain" not in html and "Choose a brain" not in html
    assert "Reading the robot's usage analytics choice" in html


def test_r05_the_robot_page_names_the_mode_and_explains_stock():
    html = (STATIC / "robot.html").read_text()
    assert '"Mode: " + (state.mode || "unknown")' not in html
    assert "In Stock mode the kit is stopped" in html


def test_r06_the_home_card_calls_the_volume_a_setting():
    handler = Handler()
    dash._get_route(handler, "/api/home")
    assert "Volume setting 100%" in handler.sent["status"]


def test_r07_search_does_not_find_local_only_rows_or_words():
    assert "'model'" in settings_ui_p_ai.JS.split("for(const id of [")[1].split("]")[0]
    voice = settings_ui_p_voice.JS
    assert "download" not in voice.split("SET.push({id:'voice'")[1].split("\n")[0]
    assert "microphone" not in voice.split("SET.push({id:'listening'")[1].split("\n")[0]


def test_r08_a_refused_ssh_login_says_to_give_the_dashboard_the_key():
    kit = robot_agent.AgentRobot("192.0.2.10", runner=lambda c, s=None: (255, "", "pollen@192.0.2.10: Permission denied (publickey,password)."))
    snapshot = kit.status()
    assert snapshot["reachable"] is False
    assert "AGENT_SSH_KEY" in snapshot["error"] and "is on the network and powered" not in snapshot["error"]
