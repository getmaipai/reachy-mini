"""The real body helper, awake and idle with the schedule run 40 times faster: it plays a library move, comes back to rest, and drops
a move the moment something is asked of it."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from body_process import Body  # noqa: E402


def _idle_lines(body):
    return [line for line in body.errors if "move: idle " in line]


def test_it_plays_a_move_comes_back_and_gives_way(tmp_path):
    body = Body(tmp_path, {"AGENT_TIME_SCALE": "40"})
    try:
        assert body.wait_for(lambda: _idle_lines(body), 15), "no idle move in 15 s: " + "\n".join(body.errors[-8:])
        started = time.time()
        time.sleep(2.0)
        assert max(abs(r["head_yaw_deg"] or 0) for r in body.pose_log() if r["call"] == "set_target" and r["t"] > started) > 12.0
        seen = len(_idle_lines(body))
        assert body.wait_for(lambda: len(_idle_lines(body)) > seen, 20)
        time.sleep(1.2)
        asked = time.time()
        body.send(command="listening")
        time.sleep(1.5)
        after = [abs(r["head_yaw_deg"] or 0) for r in body.pose_log() if r["call"] == "set_target" and asked + 0.9 < r["t"] < asked + 1.5]
        assert after and max(after) < 6.0, f"the move went on after it was asked to listen: {max(after or [0]):.1f} degrees"
    finally:
        body.stop()
