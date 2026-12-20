"""PERCEPT-40, the attention story as the running body helper lives it: a person in view keeps the head against a stray voice, a clear speaker
takes it, and once nobody is in view any voice does. The choice between face and voice is the shared scorer's."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from body_process import Body  # noqa: E402
from test_shared_scorer_process import VOICE_YAW, run, turn  # noqa: E402


def test_the_person_in_view_keeps_the_head_until_a_clear_speaker_or_an_empty_room(tmp_path):
    daemon, body = run(tmp_path)
    try:
        yaw, said = turn(body, clear=False)
        assert "skipped (holding a face)" in said and yaw < 20, (yaw, said)
        (tmp_path / "face.json").write_text("{}")                 # the person leaves the picture
        time.sleep(3.0)                                            # longer than a face is held (home_hold.HOLD_LOST_S is 4 s, turn() waits 4 more)
        yaw, said = turn(body, clear=False)
        assert "holding a face" not in said and yaw > VOICE_YAW - 20, (yaw, said)
    finally:
        body.stop()
        daemon.kill()


def test_a_person_who_returns_gets_the_head_back(tmp_path):
    daemon, body = run(tmp_path)
    assert isinstance(body, Body)
    try:
        (tmp_path / "face.json").write_text("{}")
        time.sleep(3.0)
        yaw, said = turn(body, clear=False)                        # an empty room: the voice takes the head
        assert "holding a face" not in said, (yaw, said)
        (tmp_path / "face.json").write_text('{"world_yaw_deg": %s}' % VOICE_YAW)     # someone is found where the head now looks
        time.sleep(4.0)                                            # the first turn is over and the new face is seen
        body.send(command="turn_to", yaw=-VOICE_YAW, clear=False)
        assert body.wait_for(lambda: any("skipped (holding a face)" in line for line in body.errors), 8), body.errors[-6:]
    finally:
        body.stop()
        daemon.kill()
