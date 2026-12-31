"""governor.sh says what went wrong when it cannot do its job, and leaves the daemon in a known state when it can."""
import hashlib
import os
import pathlib
import shutil
import subprocess

import fake_daemon
import pytest

AGENT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = AGENT / "governor.sh"
CHECK_EXTRA = AGENT.parent / "scripts" / "check-extra.sh"
FAKE = "class RobotBackend:\n    pass\n"


def kit(tmp_path):
    """A copy of the kit files governor.sh needs, so the script runs with HERE pointing at them."""
    here = tmp_path / "kit"
    here.mkdir()
    for name in ("governor.sh", "governed_daemon.py", "joint_limits.py"):
        shutil.copy(AGENT / name, here / name)
    return here


def python_stub(tmp_path, ok=True):
    stub = tmp_path / "python"
    stub.write_text("#!/bin/sh\nexit %d\n" % (0 if ok else 1))
    stub.chmod(0o755)
    return str(stub)


def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def run(here, env, mode="apply"):
    return subprocess.run(["bash", str(here / "governor.sh"), mode], capture_output=True, text=True, env=env)


# --- apply without Pollen's backend file: the reason and the next step are both named ---------------------------------------------------

def test_governor_apply_without_backend_exits_with_a_clear_error(tmp_path):
    missing = tmp_path / "site-packages" / "reachy_mini" / "daemon" / "backend" / "robot" / "backend.py"
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path), "AGENT_BACKEND": str(missing),
           "AGENT_DAEMON_PYTHON": python_stub(tmp_path), "AGENT_DAEMON_RESTART_URL": ""}
    result = run(kit(tmp_path), env)
    assert result.returncode == 1, result.stdout + result.stderr
    assert str(missing) in result.stderr
    assert "AGENT_BACKEND" in result.stderr and "governor.sh apply" in result.stderr
    assert not missing.exists() and not (tmp_path / "site-packages").exists()


def test_governor_undo_without_backend_exits_with_the_same_clear_error(tmp_path):
    missing = tmp_path / "backend.py"
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path), "AGENT_BACKEND": str(missing),
           "AGENT_DAEMON_PYTHON": python_stub(tmp_path), "AGENT_DAEMON_RESTART_URL": ""}
    result = run(kit(tmp_path), env, "undo")
    assert result.returncode == 1 and str(missing) in result.stderr and "AGENT_BACKEND" in result.stderr


# --- the restart route is read before it is used ---


def test_governor_a_restart_route_that_answers_is_used_and_a_dead_one_is_reported(tmp_path):
    here = kit(tmp_path)
    target = tmp_path / "backend.py"
    target.write_text(FAKE)
    server, base = fake_daemon.start({"/api/daemon/status": {"state": "running"}})
    try:
        env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path), "AGENT_BACKEND": str(target),
               "AGENT_DAEMON_PYTHON": python_stub(tmp_path), "AGENT_DAEMON_RESTART_URL": base + "/api/daemon/restart",
               "AGENT_GOVERNOR_LOADED": str(tmp_path / "loaded"), "AGENT_DAEMON_PID": str(os.getpid()),
               "AGENT_DAEMON_PROCESS_RESTART": f"touch {tmp_path / 'unit'}"}
        first = run(here, env)
        assert first.returncode == 0 and "Applied" in first.stdout
        assert server.posted == ["/api/daemon/restart"]

        server.shutdown()                              # nothing listens any more: the change is on disk but not loaded
        dead = run(here, env, "undo")
        assert dead.returncode == 0 and "reachy-mini-daemon" in dead.stderr and "/api/daemon/status" in dead.stderr
    finally:
        server.server_close()


# --- the kit stays on the Python daemon and imports the conversation app by pinned names ------------------------------------------------

def test_governor_the_kit_stays_on_the_python_daemon_and_pins_its_app_imports():
    result = subprocess.run(["bash", str(CHECK_EXTRA)], capture_output=True, text=True, cwd=str(AGENT.parent))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "conversation-app: ok" in result.stdout
    assert "python daemon: ok" in result.stdout


def test_governor_an_unpinned_conversation_app_import_fails_the_gate(tmp_path):
    own = tmp_path / "agent"
    own.mkdir()
    for name in ("home_body.py", "governed_daemon.py"):
        shutil.copy(AGENT / name, own / name)
    (own / "home_body.py").write_text((own / "home_body.py").read_text()
                                      + "\nfrom reachy_mini_conversation_app.new_face_tracker import Tracker\n")
    env = {**os.environ, "AGENT_APP_IMPORT_DIR": str(own)}
    result = subprocess.run(["bash", str(CHECK_EXTRA)], capture_output=True, text=True, cwd=str(AGENT.parent), env=env)
    assert result.returncode == 1
    assert "new_face_tracker" in result.stdout + result.stderr


def test_governor_the_rust_daemon_is_not_wired_into_the_kit():
    governor = SCRIPT.read_text()
    assert "reachy_mini/daemon/backend/robot/backend.py" in governor
    assert "systemctl restart reachy-mini-daemon" in governor
    assert "daemon_rs" not in governor and "daemon-rs" not in (AGENT / "install.sh").read_text()

@pytest.mark.parametrize("statement", [
    "from reachy_mini_conversation_app import new_face_tracker",
    "from reachy_mini_conversation_app import (\n    moves,\n    new_face_tracker as tracker,\n)",
])
def test_plan_c11_the_gate_rejects_an_unpinned_from_import(tmp_path, statement):
    (tmp_path / "body.py").write_text(statement + "\n")
    env = {**os.environ, "AGENT_APP_IMPORT_DIR": str(tmp_path)}
    result = subprocess.run(["bash", str(CHECK_EXTRA)], capture_output=True, text=True, env=env, timeout=60)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "new_face_tracker" in result.stdout + result.stderr
