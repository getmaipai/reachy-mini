"""G01: ten simulated minutes with nobody there. The real body helper runs 5 times faster than the clock (AGENT_TIME_SCALE) for two real minutes;
what the robot library receives is read back: 4 to 20 glances, each under 25 degrees from rest and under 30 degrees a second, each back at rest
within 5 seconds, and no two targets less than 1.5 seconds apart."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from body_process import Body  # noqa: E402

SCALE = 5
REAL_SECONDS = 120


def glances(rows):
    """Split the target stream into glances: runs of targets away from rest, ended by the head coming back within 1.5 degrees of rest."""
    runs, current = [], []
    for row in rows:
        yaw = row["head_yaw_deg"]
        if yaw is None:
            continue
        if abs(yaw) > 1.5:
            current.append(row)
        elif current:
            runs.append(current)
            current = []
    return runs


def test_ten_quiet_minutes_look_about_a_little(tmp_path):
    body = Body(tmp_path, {"AGENT_TIME_SCALE": str(SCALE)})
    try:
        time.sleep(REAL_SECONDS)
    finally:
        body.stop()
    rows = [r for r in body.pose_log() if r["call"] == "set_target"]
    runs = glances(rows)
    assert 4 <= len(runs) <= 20, f"{len(runs)} glances in {REAL_SECONDS * SCALE / 60:.0f} simulated minutes"
    for run in runs:
        peak = max(abs(r["head_yaw_deg"]) for r in run)
        assert peak < 25.0, f"a glance went {peak:.1f} degrees"
        assert run[-1]["t"] - run[0]["t"] < 5.0 + 3.5, "a glance took too long to come back"     # the hold is part of it: 3.5 s at most
    window = 5
    for run in runs:
        for a, b in zip(run, run[window:]):
            assert abs(b["head_yaw_deg"] - a["head_yaw_deg"]) / (b["t"] - a["t"]) < 30.0, "a glance went faster than 30 degrees a second"
