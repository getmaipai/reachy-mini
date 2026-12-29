"""Motion safety: the gate fails closed, refuses non-finite values, clears a stale held flag, and the governor patch survives a cut."""
import json
import math
import os
import pathlib
import subprocess

import pytest

import handling_watch
import motion_gate

AGENT = pathlib.Path(__file__).resolve().parents[1]


def test_a_daemon_venv_without_the_backend_file_is_not_governed(tmp_path):
    venv = tmp_path / "mini_daemon"
    backend = venv / "lib/python3.13/site-packages/reachy_mini/daemon/backend/robot/backend.py"
    venv.mkdir()
    assert motion_gate.governed(path=str(backend), beat=str(tmp_path / "beat.json"), venv=str(venv)) is False


def test_a_computer_with_no_daemon_has_nothing_to_check(tmp_path):
    venv = tmp_path / "mini_daemon"
    assert motion_gate.governed(path=str(venv / "backend.py"), beat=str(tmp_path / "b"), venv=str(venv)) is True


def test_the_default_backend_follows_the_installed_python(tmp_path, monkeypatch):
    venv = tmp_path / "mini_daemon"
    backend = venv / "lib/python3.13/site-packages/reachy_mini/daemon/backend/robot/backend.py"
    backend.parent.mkdir(parents=True)
    backend.write_text("class RobotBackend: pass\n")
    monkeypatch.delenv("AGENT_BACKEND", raising=False)
    assert motion_gate.find_backend(str(venv)) == str(backend)
    monkeypatch.setenv("AGENT_BACKEND", "/x/backend.py")
    assert motion_gate.find_backend(str(venv)) == "/x/backend.py"


@pytest.mark.parametrize("body", [
    {"head_pose": {"yaw": float("nan")}}, {"head_pose": {"pitch": float("inf")}},
    {"body_yaw": float("nan")}, {"antennas": [0.0, float("nan")]}, {"duration": float("nan")},
])
def test_non_finite_values_are_refused_and_nothing_is_sent(body):
    sent = []
    gate = motion_gate.Gate(lambda *a: sent.append(a), governed=lambda: True)
    with pytest.raises(motion_gate.MoveRefused):
        gate.call(motion_gate.GOTO, body)
    assert not sent


def test_body_yaw_is_clamped_to_the_body_limit():
    sent = []
    gate = motion_gate.Gate(lambda *a: sent.append(a), governed=lambda: True)
    gate.call(motion_gate.GOTO, {"body_yaw": math.radians(300)})
    assert math.degrees(sent[0][1]["body_yaw"]) == pytest.approx(motion_gate.BODY_YAW_LIMIT_DEG)


def test_handling_watch_off_clears_a_stale_held_flag(tmp_path, monkeypatch):
    flag = tmp_path / "handled"
    flag.write_text("")
    (tmp_path / "handled-feel").write_text("")
    monkeypatch.setattr(handling_watch, "FLAG", str(flag))
    monkeypatch.setenv("AGENT_HANDLING", "0")
    assert handling_watch.start(None, None, None, lambda m: None) is None
    assert not os.path.exists(flag) and not os.path.exists(str(flag) + "-feel")


def test_a_truncated_backend_never_overwrites_a_good_backup(tmp_path):
    good = "class RobotBackend:\n    pass\n"
    target, backup = tmp_path / "backend.py", tmp_path / "backend.py.maipai-orig"
    backup.write_text(good)
    target.write_text("class Robot")          # a power cut in the middle of a write
    python = tmp_path / "python"
    python.write_text("#!/bin/sh\nexit 0\n")
    python.chmod(0o755)
    env = {**os.environ, "AGENT_BACKEND": str(target), "AGENT_DAEMON_PYTHON": str(python), "AGENT_DAEMON_RESTART_URL": ""}
    subprocess.run(["bash", str(AGENT / "governor.sh"), "apply"], capture_output=True, text=True, env=env)
    assert backup.read_text() == good
    assert not (tmp_path / "backend.py.tmp").exists()


def test_the_governor_finds_the_backend_on_any_python():
    text = (AGENT / "governor.sh").read_text()
    assert "python3.12" not in text


def _apply(tmp_path, content, backup_content=None):
    target, backup = tmp_path / "backend.py", tmp_path / "backend.py.maipai-orig"
    target.write_text(content)
    if backup_content is not None:
        backup.write_text(backup_content)
    python = tmp_path / "python"
    python.write_text("#!/bin/sh\nexit 0\n")
    python.chmod(0o755)
    env = {**os.environ, "AGENT_BACKEND": str(target), "AGENT_DAEMON_PYTHON": str(python), "AGENT_DAEMON_RESTART_URL": ""}
    subprocess.run(["bash", str(AGENT / "governor.sh"), "apply"], capture_output=True, text=True, env=env, check=True)
    return target.read_text(), backup.read_text()


def test_the_patched_backend_holds_pollens_code_exactly_once(tmp_path):
    text, _ = _apply(tmp_path, "class RobotBackend:\n    pass\n")
    assert text.count("class RobotBackend") == 1


def test_a_daemon_update_is_patched_and_not_replaced_by_the_old_backup(tmp_path):
    new = "class RobotBackend:\n    v = 2\n"          # shorter than the old file, as an update may be
    text, backup = _apply(tmp_path, new, backup_content="class RobotBackend:\n    version_one = 'a longer old file'\n")
    assert text.startswith(new) and backup == new
