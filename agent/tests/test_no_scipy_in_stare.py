"""Look to wake runs in an interpreter that has no scipy. A warm-up line imported at the top of thermal_shed pulled the speech
player, and so scipy, into the watcher, which then crashed on the robot (2026-12-30)."""
import subprocess
import sys
from pathlib import Path

AGENT = Path(__file__).resolve().parents[1]
CODE = """
import sys, types
from unittest.mock import MagicMock
sys.modules["scipy"] = None                      # any import of scipy now fails, as on that interpreter
for name in ("reachy_mini", "reachy_mini.utils", "reachy_mini.utils.create_head_pose", "cv2", "serial", "reachy_eyes"):
    sys.modules.setdefault(name, MagicMock())
import thermal_shed, stare_feed
assert stare_feed.StareFeed.every(types.SimpleNamespace(people=[]), 0.0) > 0
import stare_watch
print("ok")
"""


def test_look_to_wake_imports_and_paces_without_scipy():
    run = subprocess.run([sys.executable, "-c", CODE], capture_output=True, text=True, cwd=AGENT)
    assert run.returncode == 0 and run.stdout.strip().endswith("ok"), run.stderr[-1500:]
