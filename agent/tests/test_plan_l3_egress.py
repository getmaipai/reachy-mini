"""verify-robot-egress.sh judges the egress mode the robot is set to, and never leaves it in a looser one."""
import os
import pathlib
import shutil
import subprocess

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
FAKE_SSH = r'''#!/bin/sh
for last; do :; done
case "$last" in
  *AGENT_EGRESS_MODE*) [ "$FAKE_MODE" = unreadable ] && exit 255; [ -n "$FAKE_MODE" ] && echo "AGENT_EGRESS_MODE=\"$FAKE_MODE\"" ;;
  *api/telemetry*) echo '{"enabled": false}' ;;
  *huggingface.co*|*1.1.1.1*) if [ "$FAKE_MODE" = closed ]; then echo 28; else echo 0; fi ;;
  *"getent hosts"*) echo 0 ;;
esac
exit 0
'''


def proof(tmp_path, mode, **extra):
    (tmp_path / "scripts" / "robot").mkdir(parents=True)
    for name in ("verify-robot-egress.sh", "robot/result.py", "robot/egress_watch.py"):
        shutil.copy(REPO / "scripts" / name, tmp_path / "scripts" / name)
    deploys = tmp_path / "deploys"
    (tmp_path / "scripts" / "agent-deploy.sh").write_text(f'echo "$AGENT_EGRESS_MODE" >> "{deploys}"\n')
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "ssh").write_text(FAKE_SSH)
    (bindir / "ssh").chmod(0o755)
    env = dict(os.environ, HOME=str(tmp_path), PATH=f"{bindir}:{os.environ['PATH']}", FAKE_MODE=mode,
               MAIPAI_ROBOT_HOST="127.0.0.1", EGRESS_SETTLE_S="0", **extra)
    result = subprocess.run(["bash", str(tmp_path / "scripts" / "verify-robot-egress.sh")], env=env,
                            capture_output=True, text=True, timeout=90)
    return result, deploys.read_text().split() if deploys.exists() else []


@pytest.mark.parametrize("mode", ["stock", ""])
def test_plan_l3_a_stock_robot_passes_and_is_not_redeployed(tmp_path, mode):
    result, deploys = proof(tmp_path, mode)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "expect=stock" in result.stdout and deploys == []


def test_plan_l3_closed_rules_wrongly_expected_of_a_stock_robot_fail(tmp_path):
    result, deploys = proof(tmp_path, "stock", EGRESS_EXPECT="closed")
    assert result.returncode == 1, result.stdout + result.stderr
    assert "closed_blocks=0" in result.stdout and deploys == []


def test_plan_l3_the_closed_proof_puts_a_closed_robot_back_to_closed(tmp_path):
    _result, deploys = proof(tmp_path, "closed", EGRESS_PROVE="1")
    assert deploys == ["closed", "closed"]


def test_plan_l3_an_unreadable_mode_changes_nothing(tmp_path):
    result, deploys = proof(tmp_path, "unreadable", EGRESS_PROVE="1")
    assert result.returncode == 1 and "mode_unreadable" in result.stdout and deploys == []
