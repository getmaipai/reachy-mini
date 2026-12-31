"""Run the robot configuration writer with system commands isolated locally."""
import os
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[2]


def test_configure_replaces_only_its_own_firewall_table(tmp_path):
    etc = tmp_path / "etc"
    (etc / "sudoers.d").mkdir(parents=True)
    bindir = tmp_path / "bin"
    bindir.mkdir()
    for name, body in {
        "systemctl": 'case "$1" in is-enabled) echo masked;; esac',
        "visudo": "exit 0",
        "nft": "exit 0",
    }.items():
        tool = bindir / name
        tool.write_text("#!/bin/sh\n" + body + "\n")
        tool.chmod(0o755)
    script = tmp_path / "configure.sh"
    script.write_text((ROOT / "scripts/robot-conf/configure.sh").read_text().replace("/etc/", f"{etc}/"))
    env = dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}")
    for _ in range(2):
        result = subprocess.run(
            ["bash", str(script), "192.0.2.10", "192.0.2.1", "192.0.2.0/24", "0",
             str(ROOT / "scripts/robot-conf/maipai.nft")],
            env=env, capture_output=True, text=True, timeout=15,
        )
        config = (etc / "nftables.conf").read_text()
        rules = (etc / "nftables.d/maipai.nft").read_text()
        assert "flush ruleset" not in config
        assert "table inet maipai\ndelete table inet maipai\ntable inet maipai {" in rules
        assert "policy drop;" in rules
        assert result.returncode == 0, result.stderr
