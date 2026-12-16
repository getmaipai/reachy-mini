"""The documented install path: `reachy-mini run` starts the host; the first-run config template ships."""

import sys

from maipai_body import cli

from maipai_body import robot_config as config


def test_example_config_template_is_found():
    assert config.example_template_path().is_file()


def test_first_run_creates_robot_toml(monkeypatch, tmp_path):
    monkeypatch.setattr("maipai_bot_host.config.example_config_path", lambda: tmp_path / "robot.toml")
    cfg = config.load_config()
    assert (tmp_path / "robot.toml").is_file()
    assert cfg.brain == "llm"


def test_run_command_starts_the_host_in_fake_mode(monkeypatch):
    seen = {}
    monkeypatch.setattr(
        cli.os, "execv", lambda exe, argv: seen.update(exe=exe, argv=argv, body=cli.os.environ.get("MAIPAI_BODY"))
    )
    monkeypatch.setattr(sys, "argv", ["reachy-mini", "run", "--fake"])
    cli.main()
    assert seen["argv"][1:] == ["-m", "maipai_body.app"]
    assert seen["body"] == "fake"
