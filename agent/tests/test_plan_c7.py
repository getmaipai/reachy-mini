"""Plan row C7: the small helpers have one definition each."""
import pathlib
import re

import motion_gate
from maipai_bot_host.expression import humane_move

ROOT = pathlib.Path(__file__).resolve().parents[2]
AGENT = sorted((ROOT / "agent").glob("*.py"))


def test_plan_c7_the_head_pose_is_read_one_way():
    assert motion_gate.pose_yaw_pitch is humane_move.pose_yaw_pitch
    assert not [p.name for p in AGENT if "def pose_yaw_pitch" in p.read_text()]


def test_plan_c7_settings_from_the_environment_are_parsed_by_the_shared_readers():
    own = re.compile(r"(float|int)\(os\.environ|os\.environ\.get\([^)]*\)\.strip\(\)\.lower\(\) (not )?in \(")
    allowed = {"AGENT_THINK_AWAY_DEG"}     # an empty value there means off, not the default
    found = [f"{p.name}: {line.strip()}" for p in AGENT for line in p.read_text().splitlines()
             if own.search(line) and not any(name in line for name in allowed)]
    assert found == []


def test_plan_c7_the_scripts_build_the_robot_key_options_in_one_place():
    setup = re.compile(r'^\s*SSH=\(ssh .*-i "\$KEY"|k=\(-i "\$KEY"', re.M)
    holders = [p.name for p in sorted((ROOT / "scripts").glob("*.sh")) if setup.search(p.read_text())]
    assert holders == []
