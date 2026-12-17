"""Pollen's play_move reads the clock twice, so a goto's last step can ask for a time just past its end. The kit clamps it."""
import os
import pathlib
import runpy
import subprocess

AGENT_DIR = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = AGENT_DIR / "move-clock.sh"

# the lines of reachy_mini/utils/interpolation.py 1.16.0 that matter
FAKE = '''def time_trajectory(t: float, method=None) -> float:
    """Compute the time trajectory value."""
    if t < 0 or t > 1:
        raise ValueError("time value is out of range [0,1]")

    return t
'''


def setup(tmp_path):
    target = tmp_path / "interpolation.py"
    target.write_text(FAKE)
    return target, {**os.environ, "AGENT_INTERPOLATION": str(target), "AGENT_DAEMON_RESTART_URL": ""}


def run(env, mode):
    return subprocess.run(["bash", str(SCRIPT), mode], capture_output=True, text=True, env=env)


def test_a_step_past_the_end_or_before_the_start_is_held_to_the_move(tmp_path):
    target, env = setup(tmp_path)
    assert run(env, "apply").returncode == 0
    time_trajectory = runpy.run_path(str(target))["time_trajectory"]
    assert time_trajectory(1.000001) == 1 and time_trajectory(-0.4) == 0 and time_trajectory(0.5) == 0.5


def test_apply_twice_changes_nothing_and_undo_restores(tmp_path):
    target, env = setup(tmp_path)
    run(env, "apply")
    once = target.read_text()
    assert run(env, "apply").returncode == 0 and target.read_text() == once
    assert run(env, "undo").returncode == 0 and target.read_text() == FAKE


def test_a_changed_pollen_file_is_left_alone(tmp_path):
    target, env = setup(tmp_path)
    target.write_text("def time_trajectory(t):\n    return t\n")
    result = run(env, "apply")
    assert result.returncode == 1 and "update the kit" in result.stderr.lower()
    assert target.read_text() == "def time_trajectory(t):\n    return t\n"


def test_the_kit_installs_runs_and_undoes_it():
    for name in ("install.sh", "agent_service.py", "brain-mode.sh"):
        assert "move-clock.sh" in (AGENT_DIR / name).read_text(), name
    assert "move-clock.sh" in (AGENT_DIR.parent / "scripts" / "robot-drift.sh").read_text()
