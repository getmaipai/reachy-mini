import os
import pathlib
import subprocess

AGENT_DIR = pathlib.Path(__file__).resolve().parents[1]


def test_deploy_hook_migrates_old_scan_default_once(tmp_path):
    kit = tmp_path / "maipai-agent"
    kit.mkdir()
    env_file = kit / "agent.env"
    env_file.write_text("AGENT_SCAN=0\nAGENT_VOLUME=60\n")
    (kit / "scan-default-migrate.sh").write_text((AGENT_DIR / "scan-default-migrate.sh").read_text())
    env = dict(os.environ, KIT=str(kit), HOME=str(tmp_path))
    hook = AGENT_DIR / "system" / "05-scan-default.sh"

    result = subprocess.run(["bash", str(hook), "apply"], env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert env_file.read_text() == "AGENT_VOLUME=60\n"
    assert (kit / ".scan-default-migrated").exists()

    env_file.write_text("AGENT_SCAN=0\nAGENT_VOLUME=60\n")
    result = subprocess.run(["bash", str(hook), "apply"], env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert env_file.read_text() == "AGENT_SCAN=0\nAGENT_VOLUME=60\n"


def test_fresh_install_uses_the_same_migration_helper():
    install = (AGENT_DIR / "install.sh").read_text()
    assert 'bash "$KIT/scan-default-migrate.sh"' in install
