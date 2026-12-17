"""governor.sh puts the motion governor into Pollen's daemon, and leaves the daemon alone when it cannot."""
import os
import pathlib
import subprocess

SPARK = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = SPARK / "governor.sh"
FAKE = "class RobotBackend:\n    pass\n"


def setup(tmp_path, imports_ok=True):
    target = tmp_path / "backend.py"
    target.write_text(FAKE)
    python = tmp_path / "python"
    python.write_text("#!/bin/sh\nexit %d\n" % (0 if imports_ok else 1))
    python.chmod(0o755)
    return target, {**os.environ, "AGENT_BACKEND": str(target), "AGENT_DAEMON_PYTHON": str(python), "AGENT_DAEMON_RESTART_URL": ""}


def run(env, mode):
    return subprocess.run(["bash", str(SCRIPT), mode], capture_output=True, text=True, env=env)


def test_apply_adds_the_governor_once_and_undo_restores(tmp_path):
    target, env = setup(tmp_path)
    assert run(env, "apply").returncode == 0
    once = target.read_text()
    assert "apply(RobotBackend)" in once and once.startswith(FAKE)
    assert run(env, "apply").returncode == 0 and target.read_text() == once
    assert run(env, "undo").returncode == 0 and target.read_text() == FAKE


def test_a_daemon_that_cannot_import_the_governor_is_left_alone(tmp_path):
    target, env = setup(tmp_path, imports_ok=False)
    result = run(env, "apply")
    assert result.returncode == 1 and "install.sh" in result.stderr
    assert target.read_text() == FAKE


def test_the_kit_installs_it_on_every_boot_and_keeps_it_in_every_mode():
    assert "governor.sh" in (SPARK / "run.sh").read_text()
    install = (SPARK / "install.sh").read_text()
    assert "governed_daemon.py" in install and "governor.sh" in install
    assert "governor.sh" not in (SPARK / "brain-mode.sh").read_text()
    drift = (SPARK.parent / "scripts" / "robot-drift.sh").read_text()
    assert "governor.sh" in drift and "governed_daemon.py" in drift
