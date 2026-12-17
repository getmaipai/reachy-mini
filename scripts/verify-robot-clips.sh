#!/usr/bin/env bash
# Intent: prove the robot says its canned "I can't reach my brain" clip within 5 seconds of losing Local Mini, says "I'm back" when it returns, never repeats a line inside the 5 minute cooldown (the second 20 s block must stay silent), and never talks over speech.
# Usage: bash scripts/verify.sh robot-clips   (about 4 minutes; needs Local Mini installed, `bash scripts/agent-deploy.sh` done; the robot's volume is held at 0 and restored, so the proof is silent)
# Method: point the app at Local Mini, stop the front twice for 20 s (65 s apart), read the kit log for the clip lines and the daemon journal for the play_sound requests; the talked-over rule is its unit test.
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
export AGENT_SSH_KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
[ -f "$AGENT_SSH_KEY" ] || export AGENT_SSH_KEY="$HOME/.ssh/id_reachy_mini"
ROBOT="${MAIPAI_ROBOT_HOST:-reachy-mini.local}"
PY=host/.venv/bin/python; [ -x "$PY" ] || PY=python3
TALK=0; (cd host && .venv/bin/python -m pytest ../agent/tests/test_clip_rules.py -q -p no:cacheprovider -k "speech" >/dev/null 2>&1) || TALK=1
bash agent/route-a/serve.sh start >/dev/null 2>&1
"$PY" -I - "$ROBOT" "$TALK" <<'PY'
import datetime
import urllib.error
import subprocess
import sys
import time

sys.path.insert(0, "scripts/robot")
sys.path.insert(0, "host")
import endpoint_turns as et
import result
from maipai_bot_host.speech.offline_clips import load_manifest

robot, talked = sys.argv[1], int(sys.argv[2])
KEY = __import__("os").environ["AGENT_SSH_KEY"]


def sh(cmd):
    return subprocess.run(["ssh", "-i", KEY, "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes", f"pollen@{robot}", cmd], capture_output=True, text=True, timeout=60).stdout


def serve(action):
    subprocess.run(["bash", "agent/route-a/serve.sh", action], capture_output=True, timeout=200, check=False)


def stamp(text):
    return datetime.datetime.strptime(text, "%Y-%m-%d %H:%M:%S")


def clip_lines(since):
    out = []
    for line in sh("grep -a ' clip ' ~/maipai-agent/agent.log | tail -40").splitlines():
        parts = line.split(" ", 3)
        if len(parts) == 4 and parts[2] == "clip" and stamp(parts[0] + " " + parts[1]) >= since:
            out.append((stamp(parts[0] + " " + parts[1]), parts[3].strip()))
    return out


if et.quiet_window_active():
    print("robot-clips: BLOCKED, the owner's quiet window is on (or starts within 8 minutes). Run this after it ends.")
    sys.exit(3)
ok, why, measured = True, "", {}
def kit_clips(value):
    sh(f"sed -i '/^AGENT_CLIPS=/d' ~/maipai-agent/agent.env; echo AGENT_CLIPS={value} >> ~/maipai-agent/agent.env; pkill -f maipai-agent/agent_service.py; true")
    subprocess.run(["ssh", "-f", "-i", KEY, "-o", "IdentitiesOnly=yes", f"pollen@{robot}", "cd ~/maipai-agent && nohup setsid bash run.sh >/dev/null 2>&1 < /dev/null &"], timeout=60, check=False)
    time.sleep(12)


was = sh(". ~/maipai-agent/agent.env; echo ${AGENT_CLIPS:-0}").strip() or "0"
quiet = et.quiet(robot)
quiet.__enter__()
step = "start"
try:
    step = "kit_clips(1)"
    kit_clips(1)
    step = "ensure_app"
    et.ensure_app(robot)
    step = "switch_local"
    et.switch(robot, "local")
    start = stamp(sh("date '+%F %T'").strip())
    losts, backs, clip_s = [], [], []
    for cycle in range(2):
        step = f"cycle_{cycle}_serve_stop"
        t_block = stamp(sh("date '+%F %T'").strip())
        serve("stop")
        time.sleep(20)
        step = f"cycle_{cycle}_serve_start"
        serve("start")
        step = f"cycle_{cycle}_connected"
        et.connected(robot, 60)
        time.sleep(8)
        lines = clip_lines(t_block)
        lost = [t for t, c in lines if c == "brain.lost"]
        back = [t for t, c in lines if c == "brain.back"]
        losts.append(len(lost))
        backs.append(len(back))
        if lost:
            clip_s.append((lost[0] - t_block).total_seconds())
    step = "clip_lines"
    allclips = clip_lines(start)
    lost_times = [t for t, c in allclips if c == "brain.lost"]
    repeats = sum(1 for a, b in zip(lost_times, lost_times[1:]) if (b - a).total_seconds() < 60)
    step = "daemon_journal_plays"
    plays = int(sh("journalctl -u reachy-mini-daemon --since '-6 min' --no-pager -o cat | grep -c 'media/play_sound'").strip() or 0)
    step = "clip_pack_check"
    pack = all(__import__("pathlib").Path("agent/clips", c.file).exists() for c in load_manifest(__import__("pathlib").Path("agent/clips/manifest.json")).clips)
    measured = {"clip_s": max(clip_s) if clip_s else 99, "repeats_in_cooldown": repeats, "back_clip": int(backs[0] >= 1 if backs else 0), "talked_over": talked, "plays": plays, "lost_clips": sum(losts)}
    checks = {"lost_first_block_only": losts == [1, 0], "clip_s": measured["clip_s"] <= 5, "repeats": repeats == 0, "back": measured["back_clip"] == 1, "talked": talked == 0, "played": plays >= 2, "pack": pack}
    ok = all(checks.values())
    why = "" if ok else " first_fail=" + ",".join(k for k, v in checks.items() if not v)
except Exception as e:  # a proof reports instead of crashing
    detail = type(e).__name__ + ":" + str(e)
    if isinstance(e, urllib.error.HTTPError):
        try:
            body = e.read().decode("utf-8", "replace").strip()[:300]
        except Exception:
            body = ""
        print(f"robot-clips: step '{step}' failed with HTTP {e.code} ({e.reason}) from {e.url}; response body: {body}. To fix it, confirm Local Mini is running and reachable, then rerun: bash scripts/verify.sh robot-clips.")
    else:
        print(f"robot-clips: step '{step}' failed: {detail}")
    ok, why = False, " first_fail=" + detail.replace(" ", "_")[:180]
finally:
    try:
        et.switch(robot, "hosted")
    except Exception:
        pass
    try:
        kit_clips(was)
    except Exception:
        pass
    quiet.__exit__(None, None, None)
text = result.line("PASS" if ok else "FAIL", "robot-clips", 22, "mini", "robot", list(measured.items()), ["clip_s<=5", "repeats_in_cooldown=0", "back_clip=1", "talked_over=0"])
result.record(text + why, "robot-clips")
sys.exit(0 if ok else 1)
PY
