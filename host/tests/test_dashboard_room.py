"""The shared room card on this robot's dashboard shows what the MaiPai Agent holds in the robot's memory."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import urllib.request
from pathlib import Path

import pytest

import maipai_body  # noqa: F401  (registers the identity and the dashboard hooks)
from maipai_body.bodies.reachy_mini.fake import FakeReachyMiniClient
from maipai_body.bodies.reachy_mini.profile import REACHY_MINI_PROFILE
from maipai_body.reachy_dashboard import robot_agent, room_source
from maipai_bot_host import room_talk_panel
from maipai_bot_host.dashboard.server import DashboardServer
from maipai_bot_host.presence import room_talk_view

BLOCK = {"talk_share": 0.6, "talk_through_wake": 1, "directions_deg": None, "background_dbfs": -52.5}
AGENT_FILE = Path(__file__).resolve().parents[2] / "agent" / "room_file.py"


@pytest.fixture
def robot(tmp_path, monkeypatch):
    """The agent's own writer, and an ssh stand-in that runs the dashboard's command against its folder."""
    spec = importlib.util.spec_from_file_location("agent_room_file", AGENT_FILE)
    agent = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(agent)
    agent.ROOM_DIR = str(tmp_path / "shm")
    asked = []

    def run(command, stdin=None):
        asked.append(command)
        done = subprocess.run(["bash", "-c", command.replace("/dev/shm/maipai-mind", agent.ROOM_DIR)], capture_output=True, text=True, timeout=30)
        return done.returncode, done.stdout, done.stderr

    monkeypatch.setattr(room_source, "TTL", 0.0)
    room_source.reset()
    server = DashboardServer(FakeReachyMiniClient(REACHY_MINI_PROFILE), REACHY_MINI_PROFILE, port=0,
                             extras={"robot_agent": robot_agent.AgentRobot("192.0.2.10", runner=run)})
    server.start()

    def card():
        with urllib.request.urlopen(f"http://127.0.0.1:{server.port}{room_talk_panel.ROUTE}", timeout=10) as got:  # noqa: S310
            return json.load(got)

    yield agent, card, asked
    server.stop()
    room_source.reset()


def values(view):
    return {sign["label"]: sign["value"] for sign in view["signs"]}


def test_the_card_shows_the_agents_values_and_nothing_once_the_file_is_gone(robot):
    agent, card, asked = robot
    assert asked == []                                  # nothing is read until the card asks
    agent.block(BLOCK)
    agent.hearing(True, "screen")
    got = card()
    assert got["room"] == "Busy" and got["help"] == "On: sound from a screen"
    assert values(got)["Steady talking"] == "60% of the last two minutes"
    agent.remove()
    got = card()
    assert got["room"] == "Not known yet" and got["help"] == room_talk_view.NOT_TALKED


def test_only_a_newer_block_is_taken_so_a_stopped_robot_goes_stale(robot, monkeypatch):
    agent, card, _ = robot
    taken = []
    real = room_talk_view.update
    monkeypatch.setattr(room_talk_view, "update", lambda block: (taken.append(block), real(block)))
    agent.block(BLOCK)
    card()
    card()
    assert len(taken) == 1
    agent.block(dict(BLOCK, talk_share=0.1))
    card()
    assert len(taken) == 2


def test_an_old_block_left_behind_is_not_shown(robot, monkeypatch):
    agent, card, _ = robot
    monkeypatch.setattr(agent.time, "time", lambda: 1000.0)
    agent.block(BLOCK)
    assert card()["room"] == "Not known yet"
