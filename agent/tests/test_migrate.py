"""A robot installed as maipai-kit moves to maipai-agent and keeps its settings."""
import pathlib
import subprocess

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "migrate.sh"


def run(home):
    fakebin = home / "bin"
    fakebin.mkdir(exist_ok=True)
    state = home / "cron"
    (fakebin / "crontab").write_text(
        f"#!/bin/bash\nif [ \"$1\" = -l ]; then cat {str(state)!r}; else cat > {str(state)!r}; fi\n"
    )
    (fakebin / "pkill").write_text("#!/bin/bash\nexit 0\n")
    for f in fakebin.iterdir():
        f.chmod(0o755)
    return subprocess.run(["bash", str(SCRIPT)], env={"HOME": str(home), "PATH": f"{fakebin}:/usr/bin:/bin"},
                          capture_output=True, text=True)


def test_an_old_install_moves_over_and_a_second_run_changes_nothing(tmp_path):
    old = tmp_path / "maipai-kit"
    old.mkdir()
    (old / "kit.env").write_text("# mine\nKIT_BRAIN_MODE=spark\nKIT_VOLUME=70\nKIT_AGENT=1\nKIT_SSH_KEY=x\n")
    (old / "kit.log").write_text("line\n")
    (old / ".ports-confirmed").write_text("")
    (old / "kit_service.py").write_text("")
    (tmp_path / "cron").write_text("@reboot /h/maipai-kit/run.sh\n5 * * * * other\n")
    for _ in range(2):
        result = run(tmp_path)
        assert result.returncode == 0, result.stderr
    new = tmp_path / "maipai-agent"
    assert (new / "agent.env").read_text() == "# mine\nAGENT_BRAIN_MODE=agent\nAGENT_VOLUME=70\nAGENT_BODY_API=1\nAGENT_SSH_KEY=x\n"
    assert (new / "agent.log").read_text() == "line\n"
    assert (new / ".ports-confirmed").exists()
    assert not (new / "kit_service.py").exists()
    assert old.is_symlink() and old.resolve() == new.resolve()
    assert (tmp_path / "cron").read_text() == "@reboot /h/maipai-agent/run.sh\n5 * * * * other\n"


def test_a_new_robot_only_gets_the_old_name_link_the_root_helper_reads(tmp_path):
    (tmp_path / "cron").write_text("")
    for _ in range(2):
        assert run(tmp_path).returncode == 0
    assert not (tmp_path / "maipai-agent").exists()
    (tmp_path / "maipai-agent").mkdir()
    assert (tmp_path / "maipai-kit").resolve() == (tmp_path / "maipai-agent").resolve()
