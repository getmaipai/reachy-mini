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
    assert (SPARK / "governed_daemon.py").is_file() and "--files-only" in install   # every file under agent/ ships (test_plan_f10_installer)
    assert 'echo "@reboot $KIT/governor.sh apply' in install
    assert 'echo "*/5 * * * * $KIT/governor.sh apply' in install
    assert "governor.sh" not in (SPARK / "brain-mode.sh").read_text()
    drift = (SPARK.parent / "scripts" / "robot-drift.sh").read_text()
    assert "governor.sh" in drift and "governed_daemon.py" in drift


# --- the daemon restart check compares what the daemon loaded with what is on disk, not file times (2026-12-25: a rollback left an old
# daemon running under a new file whose time was older than the daemon's start) ------------------------------------------------------

import hashlib
import sys

sys.path.insert(0, str(SPARK))


def sha(kit, name):
    return hashlib.sha256((kit / name).read_bytes()).hexdigest()


def marked(tmp_path, loaded_lines, wrong=None):
    """A kit copy (so file times can be set) whose governor.sh has put the mark in a fake backend; loaded_lines(kit) is what the daemon wrote."""
    import shutil
    kit = tmp_path / "kit"
    kit.mkdir()
    for name in ("governor.sh", "governed_daemon.py", "joint_limits.py"):
        shutil.copy(SPARK / name, kit / name)
    target, env = setup(tmp_path)
    run_here = lambda e, mode: subprocess.run(["bash", str(kit / "governor.sh"), mode], capture_output=True, text=True, env=e)
    assert run_here(env, "apply").returncode == 0           # now the backend carries the mark
    stamp = tmp_path / "restarted"
    loaded = tmp_path / "loaded"
    if loaded_lines is not None:
        loaded.write_text("\n".join(loaded_lines(kit)) + "\n")
    env = {**env, "AGENT_DAEMON_PID": str(os.getpid()), "AGENT_GOVERNOR_LOADED": str(loaded), "AGENT_DAEMON_PROCESS_RESTART": f"touch {stamp}"}
    return kit, env, stamp, run_here


def same(kit):
    return [f"pid {os.getpid()}", f"governed_daemon.py {sha(kit, 'governed_daemon.py')}", f"joint_limits.py {sha(kit, 'joint_limits.py')}"]


def test_a_daemon_running_the_files_on_disk_is_not_restarted(tmp_path):
    kit, env, stamp, go = marked(tmp_path, same)
    assert go(env, "apply").returncode == 0 and not stamp.exists()


def test_a_daemon_that_loaded_different_content_is_restarted_even_when_the_files_are_older_than_it(tmp_path):
    """The rollback case: the files on disk are older than the daemon (kept times), but the daemon loaded the old content."""
    kit, env, stamp, go = marked(tmp_path, lambda k: [f"pid {os.getpid()}", "governed_daemon.py " + "0" * 64, f"joint_limits.py {sha(k, 'joint_limits.py')}"])
    for name in ("governed_daemon.py", "joint_limits.py"):
        os.utime(kit / name, (1_000_000_000, 1_000_000_000))      # far older than this process: a time comparison would say "not newer"
    result = go(env, "apply")
    assert result.returncode == 0 and stamp.exists(), result.stderr
    assert "governed_daemon.py" in result.stdout


def test_a_daemon_that_never_wrote_a_record_is_restarted(tmp_path):
    """The 33d29151 daemon wrote no record: the first deploy after this one must restart it."""
    kit, env, stamp, go = marked(tmp_path, None)
    assert go(env, "apply").returncode == 0 and stamp.exists()


def test_a_record_from_another_daemon_process_does_not_count(tmp_path):
    kit, env, stamp, go = marked(tmp_path, lambda k: ["pid 1"] + same(k)[1:])
    assert go(env, "apply").returncode == 0 and stamp.exists()
