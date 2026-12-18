"""The Pollen robot library stand-in (agent/tests/accept/hw/reachy_mini) logs every head and body move to ACCEPT_POSE_LOG, one JSON line each."""
import json
import os
import subprocess
import sys
from pathlib import Path

HW = Path(__file__).parent / "hw"
CODE = """
from reachy_mini import ReachyMini
from reachy_mini.utils import create_head_pose
with ReachyMini(connection_mode='localhost_only', media_backend='no_media', log_level='ERROR') as r:
    r.goto_target(head=create_head_pose(pitch=0, yaw=20, degrees=True), body_yaw=0.1, duration=1.0)
    r.set_target(head=create_head_pose(pitch=0, yaw=-10, degrees=True))
    print(r.get_current_head_pose().shape)
"""


def test_every_move_is_logged_with_its_yaw(tmp_path):
    log = tmp_path / "poses.jsonl"
    env = dict(os.environ, PYTHONPATH=str(HW), ACCEPT_POSE_LOG=str(log))
    out = subprocess.run([sys.executable, "-c", CODE], env=env, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "(4, 4)"
    rows = [json.loads(line) for line in log.read_text().splitlines()]
    assert [r["call"] for r in rows] == ["goto_target", "set_target"]
    assert abs(rows[0]["head_yaw_deg"] - 20.0) < 0.5 and abs(rows[0]["body_yaw_rad"] - 0.1) < 1e-6 and rows[0]["duration"] == 1.0
    assert abs(rows[1]["head_yaw_deg"] + 10.0) < 0.5
    assert all(isinstance(r["t"], float) for r in rows)
