"""The dashboard's link to the robot's agent kit: what it reads, writes and refuses."""

from __future__ import annotations

import pytest

from maipai_body.reachy_dashboard import robot_agent

ENV = "# my notes\nAGENT_AUTO_SLEEP_MIN=10\nAGENT_BRAIN_MODE=agent\nOTHER=keep\n"
SCRIPT = 'echo "usage: brain-mode.sh stock|agent" >&2\n'


class Runner:
    """Stands in for ssh: records every call and answers from a tiny fake robot."""

    def __init__(self, env=ENV, script=SCRIPT, code=0):
        self.env, self.script, self.code, self.calls = env, script, code, []

    def __call__(self, command, stdin=None):
        self.calls.append((command, stdin))
        if self.code:
            return self.code, "", "ssh: connect to host: timed out"
        if command == robot_agent.READ_ENV:
            return 0, self.env, ""
        if command == robot_agent.READ_MODE_SCRIPT:
            return 0, self.script, ""
        if command == robot_agent.CHECK_RUNNING:
            return 0, "123\n", ""
        if command == robot_agent.WRITE_ENV:
            self.env = stdin
        return 0, "", ""


def kit(runner=None):
    return robot_agent.AgentRobot("reachy-mini.local", runner=runner or Runner())


def test_status_reports_mode_running_modes_and_settings():
    got = kit().status()
    assert got["reachable"] is True
    assert got["mode"] == "agent"
    assert got["running"] is True
    assert got["modes"] == ["stock", "agent"]
    assert got["settings"]["AGENT_AUTO_SLEEP_MIN"] == 10
    assert got["settings"]["AGENT_VOLUME"] == 100  # the default when agent.env says nothing
    assert got["error"] == ""


def test_home_mode_is_offered_only_when_the_robot_accepts_it():
    runner = Runner(script=SCRIPT.replace("stock|agent", "stock|agent|home"))
    assert kit(runner).status()["modes"] == ["stock", "agent", "home"]


def test_a_robot_that_still_says_spark_reads_as_agent():
    runner = Runner(env="AGENT_BRAIN_MODE=spark\n", script='echo "usage: brain-mode.sh stock|spark|home" >&2\n')
    got = kit(runner).status()
    assert got["mode"] == "agent"
    assert got["modes"] == ["stock", "agent", "home"]


def test_an_old_robot_is_switched_with_the_word_it_knows():
    runner = Runner(env="AGENT_BRAIN_MODE=spark\n", script='echo "usage: brain-mode.sh stock|spark|home" >&2\n')
    assert kit(runner).set_mode("agent")["ok"] is True
    assert "~/maipai-agent/brain-mode.sh spark" in [c for c, _ in runner.calls]


def test_unreachable_robot_says_what_to_do():
    got = kit(Runner(code=255)).status()
    assert got["reachable"] is False
    assert "robot did not answer" in got["error"].lower()


def test_save_keeps_other_lines_and_comments_and_restarts_the_kit():
    runner = Runner()
    result = kit(runner).save_settings({"AGENT_AUTO_SLEEP_MIN": 30, "AGENT_WAKE_WORD": 0})
    assert result["ok"] is True
    assert "# my notes" in runner.env and "OTHER=keep" in runner.env
    assert "AGENT_AUTO_SLEEP_MIN=30" in runner.env and "AGENT_AUTO_SLEEP_MIN=10" not in runner.env
    assert "AGENT_WAKE_WORD=0" in runner.env
    assert robot_agent.RESTART_KIT in [c for c, _ in runner.calls]


@pytest.mark.parametrize("bad", [
    {"AGENT_VOLUME": 101}, {"AGENT_VOLUME": "50; reboot"}, {"AGENT_WAKE_THRESHOLD": 0.05},
    {"AGENT_AUTO_SLEEP_MIN": -1}, {"AGENT_HOME_URL": "http://192.0.2.1"}, {"AGENT_WAKE_WORD": True}, {},
])
def test_bad_values_never_reach_the_robot(bad):
    runner = Runner()
    result = kit(runner).save_settings(bad)
    assert result["ok"] is False and result["message"]
    assert not any(c in (robot_agent.WRITE_ENV, robot_agent.RESTART_KIT) for c, _ in runner.calls)


def test_silent_start_change_runs_its_script():
    runner = Runner()
    kit(runner).save_settings({"AGENT_SILENT_START": 0})
    assert robot_agent.SILENT_START in [c for c, _ in runner.calls]


def test_stock_mode_save_does_not_start_the_kit():
    runner = Runner(env="AGENT_BRAIN_MODE=stock\n")
    assert kit(runner).save_settings({"AGENT_VOLUME": 80})["ok"] is True
    assert robot_agent.RESTART_KIT not in [c for c, _ in runner.calls]


def test_set_mode_accepts_only_offered_modes():
    runner = Runner()
    assert kit(runner).set_mode("home")["ok"] is False
    assert kit(runner).set_mode("stock; reboot")["ok"] is False
    assert kit(runner).set_mode("stock")["ok"] is True
    assert "~/maipai-agent/brain-mode.sh stock" in [c for c, _ in runner.calls]


class Stopped(Runner):
    """A robot whose kit is not running: pgrep answers 1, which is not an ssh failure."""

    def __call__(self, command, stdin=None):
        if command == robot_agent.CHECK_RUNNING:
            self.calls.append((command, stdin))
            return 1, "", ""
        return super().__call__(command, stdin)


def test_a_stopped_kit_is_still_a_reachable_robot():
    got = kit(Stopped()).status()
    assert got["reachable"] is True and got["running"] is False and got["error"] == ""


def test_saving_to_a_stopped_kit_keeps_kit_env():
    runner = Stopped()
    assert kit(runner).save_settings({"AGENT_VOLUME": 80})["ok"] is True
    assert "# my notes" in runner.env and "OTHER=keep" in runner.env


def test_nothing_is_written_when_the_robot_cannot_be_read():
    runner = Runner(code=255)
    result = kit(runner).save_settings({"AGENT_VOLUME": 80})
    assert result["ok"] is False and result["message"]
    assert not any(c == robot_agent.WRITE_ENV for c, _ in runner.calls)


def test_the_robot_is_reached_over_ipv4_so_the_login_does_not_stall(monkeypatch):
    seen = []

    def fake_run(argv, **kwargs):
        seen.append(argv)
        return type("Done", (), {"returncode": 0, "stdout": "", "stderr": ""})()

    monkeypatch.setattr(robot_agent.subprocess, "run", fake_run)
    robot_agent._default_runner("reachy-mini.local", None)("true")
    assert "AddressFamily=inet" in seen[0]
