#!/usr/bin/env bash
# Intent: prove auto-sleep is honest: the robot never sleeps while a conversation is alive, and sleeps once it has been quiet.
# Usage: bash scripts/verify.sh robot-sleep   (about 8 minutes; sets AGENT_AUTO_SLEEP_MIN=2 for the run and puts the old value back; volume held at 0, so it is silent; needs the robot on Stock with the app reachable)
# Method: restart the kit with a 2 minute auto-sleep, send a typed turn every 45 s for 200 s and watch the head pose each 10 s, then stop and wait up to 5 minutes for the sleep pose.
# Placement: bot-owned verify mode. Upstream: none. The eyes-follow-the-move part (intent table, pool of 47) waits for the eyes board and is not proved here.
cd "$(dirname "$0")/.." || exit 2
export AGENT_SSH_KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
[ -f "$AGENT_SSH_KEY" ] || export AGENT_SSH_KEY="$HOME/.ssh/id_reachy_mini"
ROBOT="${MAIPAI_ROBOT_HOST:-reachy-mini.local}"
PY=host/.venv/bin/python; [ -x "$PY" ] || PY=python3
"$PY" -I - "$ROBOT" <<'PY'
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, "scripts/robot")
sys.path.insert(0, "host")
import endpoint_turns as et
import result
from maipai_body.bodies.reachy_mini import app_endpoint as ae

robot = sys.argv[1]
KEY = os.environ["AGENT_SSH_KEY"]


def sh(cmd):
    return subprocess.run(["ssh", "-i", KEY, "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes", f"pollen@{robot}", cmd], capture_output=True, text=True, timeout=90).stdout


def asleep():
    with urllib.request.urlopen(f"http://{robot}:8000/api/state/full", timeout=5) as r:  # noqa: S310
        h = json.loads(r.read())["head_pose"]
    return h["pitch"] > 0.3 and h["z"] < -0.03


def restart_kit():
    sh("pkill -f maipai-agent/agent_service.py; true")
    time.sleep(3)
    subprocess.run(["ssh", "-f", "-i", KEY, "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes", f"pollen@{robot}", "cd ~/maipai-agent && nohup setsid bash run.sh >/dev/null 2>&1 < /dev/null &"], capture_output=True, text=True, timeout=60, check=False)
    time.sleep(8)


if et.quiet_window_active():
    print("robot-sleep: BLOCKED, the owner's quiet window is on (or starts within 8 minutes). Run this after it ends.")
    sys.exit(3)
old = sh(". ~/maipai-agent/agent.env; echo ${AGENT_AUTO_SLEEP_MIN:-10}").strip() or "10"
ok, why, measured = True, "", {}
quiet = et.quiet(robot)
quiet.__enter__()
try:
    sh("sed -i 's/^AGENT_AUTO_SLEEP_MIN=.*/AGENT_AUTO_SLEEP_MIN=2/' ~/maipai-agent/agent.env")
    restart_kit()
    et.ensure_app(robot)
    et.switch(robot, "hosted")
    if asleep():
        urllib.request.urlopen(urllib.request.Request(f"http://{robot}:8000/api/move/play/wake_up", b"", method="POST"), timeout=10).read()
        time.sleep(15)
    slept_mid = 0
    start = time.monotonic()
    next_turn = 0.0
    while time.monotonic() - start < 200:
        if time.monotonic() - start >= next_turn:
            next_turn += 45
            try:
                ae._call(robot, "conversation.say", {"text": et.QUESTIONS[int(next_turn // 45) % len(et.QUESTIONS)]})
            except ae.AppEndpointError:
                pass
        if asleep():
            slept_mid = 1
        time.sleep(10)
    slept_after = 0
    quiet_start = time.monotonic()
    while time.monotonic() - quiet_start < 300:
        if asleep():
            slept_after = 1
            break
        time.sleep(10)
    measured = {"intents": "skipped_eyes_absent", "matches_robot": "skipped_eyes_absent", "slept_mid_talk": slept_mid, "slept_after_quiet": slept_after, "slept_after_quiet_s": round(time.monotonic() - quiet_start)}
    ok = slept_mid == 0 and slept_after == 1
    why = "" if ok else " first_fail=" + ("slept_mid_talk" if slept_mid else "no_sleep_after_quiet")
except Exception as exc:  # a proof reports instead of crashing
    ok, why = False, " first_fail=" + (type(exc).__name__ + ":" + str(exc)).replace(" ", "_")[:90]
finally:
    sh(f"sed -i 's/^AGENT_AUTO_SLEEP_MIN=.*/AGENT_AUTO_SLEEP_MIN={old}/' ~/maipai-agent/agent.env")
    restart_kit()
    quiet.__exit__(None, None, None)
text = result.line("PARTIAL" if ok else "FAIL", "robot-sleep", 18, "stock", "robot", list(measured.items()), ["slept_mid_talk=0", "slept_after_quiet=1", "intents=41", "matches_robot=1"])
result.record(text + why, "robot-sleep")
sys.exit(0 if ok else 1)
PY
