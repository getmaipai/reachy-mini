"""Jesse, 2026-12-18: "instead of one smooth pan it feels like 3 turns on a screwdriver". A voice turn of 40 degrees and the face
refinement 8 degrees further, asked while the first is under way, must be one continuous pan: the head never nearly stops between the
first and last sample, the speed stays under the governor's ceiling, and the jerk is bounded.

The real move_head of home_body.py runs against the library and move-queue stand-ins in hw/ (every set_target is logged with its time)."""
import json
import os
import sys
import time
from pathlib import Path

import pytest

HW = Path(__file__).parent / "hw"
sys.path.insert(0, str(Path(__file__).parents[2]))


def yaw_series(log):
    rows = [json.loads(line) for line in Path(log).read_text().splitlines()]
    return [(r["t"], r["head_yaw_deg"]) for r in rows if r["call"] == "set_target" and r["head_yaw_deg"] is not None]


def speeds(series, window=5):
    """Degrees per second over `window` samples (0.1 s at 50 Hz), so a single tick of rounding does not read as a stop."""
    return [(series[i + window][0], abs(series[i + window][1] - series[i][1]) / (series[i + window][0] - series[i][0]))
            for i in range(len(series) - window)]


@pytest.fixture
def robot_and_manager(tmp_path, monkeypatch):
    """The stand-in libraries are put in place for this test only: sys.modules and sys.path are put back after, so later tests see the real names."""
    before_modules, before_path = dict(sys.modules), list(sys.path)
    for name in [n for n in sys.modules if n.split(".")[0] in ("reachy_mini", "reachy_mini_conversation_app", "home_body")]:
        del sys.modules[name]
    sys.path.insert(0, str(HW))
    log = tmp_path / "poses.jsonl"
    monkeypatch.setenv("ACCEPT_POSE_LOG", str(log))
    from reachy_mini import ReachyMini
    from reachy_mini_conversation_app.moves import MovementManager
    robot = ReachyMini()
    manager = MovementManager(robot)
    yield robot, manager, log
    manager.stop()
    sys.modules.clear()
    sys.modules.update(before_modules)
    sys.path[:] = before_path


def test_a_voice_turn_and_the_face_after_it_are_one_pan(robot_and_manager):
    import home_body
    import motion_gate

    robot, manager, log = robot_and_manager
    home_body._under_way = None
    home_body.move_head(robot, manager, 40.0, 0.0, 1.0, source="voice")
    time.sleep(0.45)                                                       # the face refinement arrives while the head is moving
    home_body.move_head(robot, manager, 48.0, 0.0, 0.6, source="face lock")
    time.sleep(2.2)
    series = yaw_series(log)
    assert series[-1][1] == pytest.approx(48.0, abs=1.0), "the head did not reach the face"
    v = speeds(series)
    peak = max(s for _, s in v)
    assert peak <= motion_gate.CEILING_DEG_PER_S * 1.02, f"peak {peak:.1f} deg/s is over the governor ceiling"
    above = [t for t, s in v if s >= 0.15 * peak]
    start, end = above[0], above[-1]
    dips = [(t, s) for t, s in v if start <= t <= end and s < 0.15 * peak]
    assert not dips, f"the pan stopped mid-way: {dips[:3]}"
    wide = speeds(series, window=10)                       # 0.2 s windows: one repeated tick at a join is not a jerk
    accel = [abs(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(wide[::5], wide[5::5])]
    print(f"pan numbers: peak {peak:.1f} deg/s, lowest speed inside the pan {min(s for t, s in v if start <= t <= end):.1f} deg/s, max acceleration (0.2 s windows) {max(accel):.0f} deg/s2")
    assert max(accel) < 300.0, "the speed changed too fast (jerk)"
    assert len([1 for q in manager.queue]) <= 1


def test_the_old_two_step_turn_would_have_stopped_mid_pan(robot_and_manager):
    """The measuring stick works: two moves that each start and end at rest do show a stop."""
    import home_body

    robot, manager, log = robot_and_manager
    home_body._under_way = None
    home_body.move_head(robot, manager, 40.0, 0.0, 1.0, source="voice")
    time.sleep(1.4)                                                         # the first one has finished: head at rest
    home_body.move_head(robot, manager, 48.0, 0.0, 0.6, source="face lock")
    time.sleep(1.2)
    v = speeds(yaw_series(log))
    peak = max(s for _, s in v)
    above = [t for t, s in v if s >= 0.15 * peak]
    assert any(s < 0.15 * peak for t, s in v if above[0] <= t <= above[-1])
