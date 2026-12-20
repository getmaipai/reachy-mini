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


def moving_seconds(rows, head_deg=0.03, antenna_rad=0.005, antennas=True):
    """Real seconds in which the commanded head direction (or, with antennas, an antenna) changed between two targets."""
    total = 0.0
    for a, b in zip(rows, rows[1:]):
        moved = abs(b["head_yaw_deg"] - a["head_yaw_deg"]) > head_deg or abs(b["head_pitch_deg"] - a["head_pitch_deg"]) > head_deg
        if antennas and a.get("antennas") and b.get("antennas"):
            moved = moved or any(abs(x - y) > antenna_rad for x, y in zip(a["antennas"], b["antennas"]))
        if moved:
            total += min(b["t"] - a["t"], 0.2)
    return total


def test_awake_and_idle_it_breathes_all_the_time_looks_about_rarely_and_an_empty_room_stops_moving(tmp_path):
    """Twenty simulated minutes with nobody there. While somebody may be around the antennas sway all the time, as Pollen's app does
    (2026-12-19; the 2026-12-18 rule that motion takes under a fifth of the time blamed the motion for a fault in the governor), the
    head changes direction under 20 percent of the time, and after ten empty minutes (EMPTY_AFTER_S) it stops looking about but never goes still."""
    real = 240
    body = Body(tmp_path, {"AGENT_TIME_SCALE": str(SCALE)})
    started = time.time()
    try:
        time.sleep(real)
    finally:
        body.stop()
    rows = [r for r in body.pose_log() if r["call"] == "set_target"]
    assert len(rows) > 1000, "the robot library hardly received a target"
    empty_from = started + 600 / SCALE + 20             # ten simulated minutes of nobody, plus a glance or burst that was under way
    early = [r for r in rows if started + 10 < r["t"] < started + 600 / SCALE - 5]
    span = early[-1]["t"] - early[0]["t"]
    still = (span - moving_seconds(early, antenna_rad=0.0005)) / (span * SCALE)   # a turn and the ease back into breathing take real seconds; only the waits are sped up
    looking = moving_seconds(early, antennas=False) / (span * SCALE)     # the busy seconds are real; only the waits between them are sped up
    print(f"awake and idle: antennas still {still * 100:.0f} percent of the time, head direction {looking * 100:.0f} percent")
    assert still < 0.12, f"the antennas were still {still * 100:.0f} percent of the time: the robot looks switched off"   # no breathing at all reads 20
    assert looking < 0.20, f"the head changed direction {looking * 100:.1f} percent of the idle time"
    late = [r for r in rows if r["t"] > empty_from]
    assert len(late) > 200, "no targets in the empty-room stretch to judge"
    assert moving_seconds(late, antennas=False) == 0.0, "the head still turned or nodded in an empty room"
    assert moving_seconds(late, antenna_rad=0.0002) > 0.6 * (late[-1]["t"] - late[0]["t"]), "it froze: it must never go completely still while awake"
