"""The Stock mode restores saved originals and prevents agent runtime behavior."""
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODE = ROOT / "brain-mode.sh"


def run(home, mode, crontab, *, fail_restore=False):
    fakebin = home / "bin"
    fakebin.mkdir(exist_ok=True)
    state = home / "active-crontab"
    if crontab is not None:
        state.write_text(crontab)
    (fakebin / "crontab").write_text(
        "#!/bin/bash\n"
        f"state={str(state)!r}\n"
        "if [ \"${1:-}\" = -l ]; then [ -f \"$state\" ] && cat \"$state\"; exit $?; fi\n"
        "if [ \"${1:-}\" = -r ]; then rm -f \"$state\"; exit 0; fi\n"
        "if [ \"${1:-}\" = - ]; then cat > \"$state\"; exit 0; fi\n"
        "if [ \"${FAIL_RESTORE:-0}\" = 1 ]; then exit 1; fi\n"
        "cp \"$1\" \"$state\"\n"
    )
    for cmd in ("pkill", "setsid"):
        (fakebin / cmd).write_text("#!/bin/bash\nexit 0\n")
    log = home / "curl-args.log"
    (fakebin / "curl").write_text(
        "#!/bin/bash\n"
        f"printf '%s\\n' \"$*\" >> {str(log)!r}\n"
        "exit 0\n"
    )
    for path in fakebin.iterdir():
        path.chmod(0o755)
    env = {"HOME": str(home), "PATH": f"{fakebin}:/usr/bin:/bin", "FAIL_RESTORE": "1" if fail_restore else "0"}
    return subprocess.run(["bash", str(MODE), mode], env=env, capture_output=True, text=True)


def test_stock_restores_saved_files_and_agent_reapplies(tmp_path):
    kit = tmp_path / "maipai-agent"
    conf = tmp_path / ".config/reachy_mini/conversation_app"
    kit.mkdir(parents=True)
    conf.mkdir(parents=True)
    (kit / "agent.env").write_text("AGENT_BRAIN_MODE=agent\n")
    (kit / "originals").mkdir()
    (kit / "originals/startup_settings.json").write_text('{"profile":"stock"}\n')
    (conf / "startup_settings.json").write_text('{"profile":"user_personalities/silent_start"}\n')
    (kit / "originals/crontab").write_text("@reboot pollen-stock\n")
    (tmp_path / "active-crontab").write_text("@reboot maipai-agent/run.sh\n")

    stock = run(tmp_path, "stock", None)
    assert stock.returncode == 0, stock.stderr
    assert '"profile":"stock"' in (conf / "startup_settings.json").read_text()
    assert "AGENT_BRAIN_MODE=stock" in (kit / "agent.env").read_text()
    assert "pollen-stock" in (tmp_path / "active-crontab").read_text()

    agent = run(tmp_path, "agent", None)
    assert agent.returncode == 0, agent.stderr
    assert "AGENT_BRAIN_MODE=agent" in (kit / "agent.env").read_text()
    assert sum("maipai-agent/" in x for x in (tmp_path / "active-crontab").read_text().splitlines()) == 3


def test_stock_ignores_unsaved_agent_state_without_originals(tmp_path):
    kit = tmp_path / "maipai-agent"
    conf = tmp_path / ".config/reachy_mini/conversation_app"
    kit.mkdir(parents=True)
    conf.mkdir(parents=True)
    (kit / "agent.env").write_text("AGENT_BRAIN_MODE=agent\n")
    (conf / "startup_settings.json").write_text('{"profile":"user_personalities/silent_start"}\n')
    (tmp_path / "active-crontab").write_text("@reboot maipai-agent/run.sh\n@reboot maipai-agent/default-volume.sh\n@reboot other-job\n")

    stock = run(tmp_path, "stock", None)
    assert stock.returncode == 0, stock.stderr
    assert not (conf / "startup_settings.json").exists()
    lines = (tmp_path / "active-crontab").read_text().splitlines()
    assert not any("maipai-agent/run.sh" in line or "maipai-agent/default-volume.sh" in line for line in lines)
    assert "@reboot other-job" in lines

    calls = (tmp_path / "curl-args.log").read_text()
    assert "/api/volume/set" in calls
    assert "62" in calls


def test_stock_keeps_the_separate_governor_schedule(tmp_path):
    kit = tmp_path / "maipai-agent"
    kit.mkdir(parents=True)
    (kit / "agent.env").write_text("AGENT_BRAIN_MODE=agent\n")
    governor = "*/5 * * * * /home/pollen/maipai-agent/governor.sh apply\n"
    (tmp_path / "active-crontab").write_text(governor + "@reboot /home/pollen/maipai-agent/run.sh\n")
    result = run(tmp_path, "stock", None)
    assert result.returncode == 0, result.stderr
    assert governor.strip() in (tmp_path / "active-crontab").read_text().splitlines()


def test_stock_drops_polluted_crontab_original(tmp_path):
    kit = tmp_path / "maipai-agent"
    conf = tmp_path / ".config/reachy_mini/conversation_app"
    kit.mkdir(parents=True)
    conf.mkdir(parents=True)
    (kit / "agent.env").write_text("AGENT_BRAIN_MODE=agent\n")
    (kit / "originals").mkdir()
    (kit / "originals/crontab").write_text("@reboot maipai-agent/run.sh\n@reboot other-job\n")
    (tmp_path / "active-crontab").write_text("@reboot maipai-agent/run.sh\n@reboot maipai-agent/default-volume.sh\n@reboot other-job\n")

    stock = run(tmp_path, "stock", None)
    assert stock.returncode == 0, stock.stderr
    lines = (tmp_path / "active-crontab").read_text().splitlines()
    assert not any("maipai-agent" in line for line in lines)
    assert "@reboot other-job" in lines


def test_stock_failed_restore_keeps_current_crontab_and_reports_recovery(tmp_path):
    kit = tmp_path / "maipai-agent"
    kit.mkdir(parents=True)
    (kit / "originals").mkdir()
    saved = "@reboot pollen-stock\n@reboot firewall-guard\n"
    current = "@reboot firewall-guard\n@reboot maipai-agent/run.sh\n"
    (kit / "originals/crontab").write_text(saved)
    (tmp_path / "active-crontab").write_text(current)

    stock = run(tmp_path, "stock", None, fail_restore=True)

    assert stock.returncode != 0
    assert (tmp_path / "active-crontab").read_text() == current
    assert "could not restore saved crontab" in stock.stderr
    assert "Restore" in stock.stderr and "manually" in stock.stderr


def test_stock_keeps_new_crontab_lines_when_saved_copy_is_stale(tmp_path):
    kit = tmp_path / "maipai-agent"
    kit.mkdir(parents=True)
    (kit / "originals").mkdir()
    (kit / "originals/crontab").write_text("@reboot pollen-stock\n@reboot old-job\n")
    (tmp_path / "active-crontab").write_text(
        "@reboot pollen-stock\n@reboot old-job\n@reboot firewall-guard\n"
        "@reboot maipai-agent/run.sh\n@reboot maipai-agent/default-volume.sh\n"
    )

    stock = run(tmp_path, "stock", None)

    assert stock.returncode == 0, stock.stderr
    lines = (tmp_path / "active-crontab").read_text().splitlines()
    assert "@reboot firewall-guard" in lines
    assert "@reboot old-job" in lines
    assert not any("maipai-agent/" in line for line in lines)


def test_stock_undoes_the_camera_edit_and_agent_does_not(tmp_path):
    kit = tmp_path / "maipai-agent"
    kit.mkdir(parents=True)
    (kit / "agent.env").write_text("AGENT_BRAIN_MODE=agent\n")
    called = tmp_path / "camera-calls"
    (kit / "camera-color.sh").write_text(f"#!/bin/bash\necho \"$1\" >> {str(called)!r}\n")
    (kit / "camera-color.sh").chmod(0o755)

    agent = run(tmp_path, "agent", "")
    assert agent.returncode == 0, agent.stderr
    assert not called.exists() or "undo" not in called.read_text()

    stock = run(tmp_path, "stock", None)
    assert stock.returncode == 0, stock.stderr
    assert called.read_text().split()[-1] == "undo"


def test_the_mode_is_called_agent_and_the_old_word_still_works(tmp_path):
    kit = tmp_path / "maipai-agent"
    kit.mkdir()
    (kit / "originals").mkdir()
    (kit / "agent.env").write_text("AGENT_BRAIN_MODE=stock\n")
    for word in ("agent", "spark"):
        result = run(tmp_path, word, "")
        assert result.returncode == 0, result.stderr
        assert "AGENT_BRAIN_MODE=agent" in (kit / "agent.env").read_text()
