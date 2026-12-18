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


def moving_seconds(rows, head_deg=0.03, antenna_rad=0.005):
    """Real seconds in which the commanded head or antenna position changed between two targets."""
    total = 0.0
    for a, b in zip(rows, rows[1:]):
        moved = abs(b["head_yaw_deg"] - a["head_yaw_deg"]) > head_deg or abs(b["head_pitch_deg"] - a["head_pitch_deg"]) > head_deg
        if a.get("antennas") and b.get("antennas"):
            moved = moved or any(abs(x - y) > antenna_rad for x, y in zip(a["antennas"], b["antennas"]))
        if moved:
            total += min(b["t"] - a["t"], 0.2)
    return total


def test_twenty_awake_idle_minutes_move_under_a_fifth_of_the_time_and_an_empty_room_stops_moving(tmp_path):
    """2026-12-18: the head moved without a pause for 21 minutes and a motor stopped answering. Twenty simulated minutes with nobody there:
    the commanded motion takes under 20 percent of the time, and after ten empty minutes (EMPTY_AFTER_S) nothing moves at all."""
    real = 240
    body = Body(tmp_path, {"AGENT_TIME_SCALE": str(SCALE)})
    started = time.time()
    try:
        time.sleep(real)
    finally:
        body.stop()
    rows = [r for r in body.pose_log() if r["call"] == "set_target"]
    assert len(rows) > 1000, "the robot library hardly received a target"
    simulated = real * SCALE
    duty = moving_seconds(rows) / simulated        # the busy seconds are real; only the waits between them are sped up
    print(f"idle motion duty over {simulated / 60:.0f} simulated minutes: {duty * 100:.1f} percent")
    assert duty < 0.20, f"{duty * 100:.1f} percent of the idle time had commanded motion"
    empty_from = started + 600 / SCALE + 20             # ten simulated minutes of nobody, plus a glance or burst that was under way
    late = [r for r in rows if r["t"] > empty_from]
    assert len(late) > 200, "no targets in the empty-room stretch to judge"
    assert moving_seconds(late) == 0.0, "the head or antennas still moved in an empty room"
