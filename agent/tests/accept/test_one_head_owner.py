"""G03: every head move the body helper makes is asked of the one head owner. The real helper process runs against the library and move-queue
stand-ins; each move it queues is logged with whether it was queued from inside a HeadController call (head_control.inside_owner)."""
import math
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from body_process import Body  # noqa: E402


@pytest.fixture
def body(tmp_path):
    b = Body(tmp_path)
    yield b
    b.stop()


def test_every_move_the_helper_queues_came_through_the_owner(body):
    commands = [dict(command="turn_to", yaw=30.0), dict(command="look_up"), dict(command="cue", cue="offer", bearing_rad=math.pi / 4),
                dict(command="cue", cue="notice", bearing_rad=math.pi / 3), dict(command="cue", cue="relax"), dict(command="turn_to", yaw=-35.0)]
    for command in commands:
        before, said = len(body.moves_queued()), len(body.errors)
        body.send(**command)
        # either it moved the head, or the helper said why it did not (busy, nothing to relax): both are an answer
        assert body.wait_for(lambda: len(body.moves_queued()) > before or any("skipped" in line for line in body.errors[said:]), 6), \
            f"{command} did nothing and said nothing: {body.errors[-4:]}"
        time.sleep(2.6)                                   # past the gap that merges two turns and the cue gap
    queued = body.moves_queued()
    assert len(queued) >= 6
    stray = [row for row in queued if row["owned"] is not True]
    assert stray == [], f"moves queued without asking the head owner: {stray}"
    assert len(body.pose_log()) > 20, "the robot library never received a target"
