"""PERCEPT-41, from outside the process: the real body helper holds a face, and a voice from elsewhere takes the head only when the
shared scorer (maipai_bot_host.presence.interest) says so. A second run with a different scorer installed behaves differently."""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import maipai_bot_host

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from body_process import AGENT, Body  # noqa: E402

VOICE_YAW = 50.0


def run(tmp_path, extra_path=None):
    """Start the daemon stand-in with a person straight ahead, then the helper; call(clear) sends one voice turn."""
    face = tmp_path / "face.json"
    face.write_text(json.dumps({"world_yaw_deg": 0}))
    daemon = subprocess.Popen([sys.executable, "-u", str(HERE / "daemon_main.py")], stdout=subprocess.PIPE, text=True,
                              env=dict(os.environ, ACCEPT_FACE_FILE=str(face), ACCEPT_POSE_LOG=str(tmp_path / "poses.jsonl")))
    env = {"AGENT_API": daemon.stdout.readline().strip()}
    if extra_path:
        env["PYTHONPATH"] = f"{extra_path}:{HERE / 'hw'}:{AGENT}"
    return daemon, Body(tmp_path, env)


def turn(body, clear):
    """Send the voice turn Home's client sends and return (the head's largest yaw afterwards, what the helper said)."""
    time.sleep(4.0)                                        # the face is seen and held; any earlier turn's gap has passed
    mark, said = len(body.pose_log()), len(body.errors)
    body.send(command="turn_to", yaw=VOICE_YAW, clear=clear)
    time.sleep(2.0)
    yaws = [row["head_yaw_deg"] for row in body.pose_log()[mark:] if row["head_yaw_deg"] is not None]
    return max(yaws, default=0.0), "\n".join(body.errors[said:])


def test_a_clear_speaker_takes_the_head_from_a_held_face_and_a_stray_voice_does_not(tmp_path):
    daemon, body = run(tmp_path)
    try:
        yaw, said = turn(body, clear=False)
        assert "skipped (holding a face)" in said and yaw < 20, (yaw, said)
        yaw, said = turn(body, clear=True)
        assert "holding a face" not in said and yaw > 30, (yaw, said)
    finally:
        body.stop()
        daemon.kill()


def test_the_choice_is_the_shared_scorers_so_another_scorer_changes_it(tmp_path):
    other = tmp_path / "other_library"
    shutil.copytree(Path(maipai_bot_host.__file__).parent, other / "maipai_bot_host")
    scorer = other / "maipai_bot_host" / "presence" / "interest.py"
    scorer.write_text(scorer.read_text() + '\n\nInterestScorer.step = lambda self, now, candidates: "face"     # this build always stays on the face\n')
    daemon, body = run(tmp_path, other)
    try:
        yaw, said = turn(body, clear=True)
        assert "skipped (holding a face)" in said and yaw < 20, (yaw, said)
    finally:
        body.stop()
        daemon.kill()
