#!/usr/bin/env bash
# Intent: measure on the real robot which frame the daemon's voice direction (/api/state/doa) is in: relative to the head or relative to the body.
# Usage: bash scripts/verify.sh robot-doa-frame   (needs the robot asleep and this Mac's speaker at a modest volume; the Mac must not move during the run)
# It stops the kit for the run (holding its lock), turns the motors on, holds the body at 0 and moves the head by 40 degree steps (0, 40, 0, -40, 0, 40, 0),
# each step over 3 s (peak under 30 degrees a second), while this Mac reads a text aloud. At each stop it logs the angle for 8 s and keeps the readings
# the daemon marks as speech. The result is the slope of the angle against the head yaw: about -1 or +1 means head-relative, about 0 means body-relative.
# Evidence: .runs/robot-doa-frame.tsv (one row per reading). It ends with the head at the front, the robot asleep and the kit running again.
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
HOST="${MAIPAI_ROBOT_HOST:-reachy-mini.local}"
SSH=(ssh -o ConnectTimeout=10 -o BatchMode=yes)
[ -f "$KEY" ] && SSH+=(-i "$KEY" -o IdentitiesOnly=yes)
mkdir -p .runs
RAW=".runs/robot-doa-frame-raw.json"
command -v say >/dev/null || { echo "FAIL robot-doa-frame: this machine has no 'say' command to read the text aloud. Run it on a Mac next to the robot."; exit 1; }

ASLEEP='! pgrep -f "maipai-agent/home_bod[y].py" >/dev/null && curl -s -m3 localhost:8000/api/state/full | grep -q "\"control_mode\":\"disabled\"" && ! grep -a "waking up\|going to sleep\|service start" ~/maipai-agent/agent.log | tail -1 | grep -q "waking up"'
"${SSH[@]}" "pollen@$HOST" "$ASLEEP" || { echo "FAIL robot-doa-frame: the robot is awake, waking or cannot be reached. Run this while it sleeps, so nobody is cut off."; exit 1; }

TEXT="This is a test of where the robot hears a voice. The speaker does not move. One, two, three, four, five, six, seven, eight, nine, ten. The quick brown fox jumps over the lazy dog."
( for _ in 1 2 3 4 5 6 7 8 9 10 11 12; do say -r 170 "$TEXT"; done ) &
SAY=$!

"${SSH[@]}" "pollen@$HOST" "$ASLEEP"' || exit 42; for p in $(pgrep -f "^flock -w 30 /tmp/maipai-agent.lock") $(pgrep -f "^/home/pollen/maipai-agent/.venv/bin/python"); do kill $p; done; sleep 2; cat > /tmp/maipai-doa-driver.py; flock -w 20 /tmp/maipai-agent.lock python3 /tmp/maipai-doa-driver.py 2>/tmp/maipai-doa-driver.err; rc=$?; [ $rc = 0 ] || { echo "robot: driver exit $rc; with no traceback below, the kit lock was still held after 20 s" >&2; tail -5 /tmp/maipai-doa-driver.err >&2; }; rm -f /tmp/maipai-doa-driver.py; exit $rc' > "$RAW" <<'PY'
import json
import math
import time
import urllib.request

API = "http://127.0.0.1:8000"
STEPS_DEG = [0, 40, 0, -40, 0, 40, 0]
MOVE_S = 3.0                 # 40 degrees with the min-jerk profile peaks at 25 degrees a second
DWELL_S = 8.0


def call(path, payload=None, method="POST"):
    try:
        data = json.dumps(payload or {}).encode() if method == "POST" else None
        request = urllib.request.Request(API + path, data=data, method=method, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.loads(response.read() or b"null")
    except Exception:
        return None


def goto(yaw_deg, seconds):
    call("/api/move/goto", {"head_pose": {"x": 0, "y": 0, "z": 0, "roll": 0, "pitch": 0, "yaw": math.radians(yaw_deg)}, "body_yaw": 0.0, "duration": seconds})
    time.sleep(seconds + 0.7)


rows = []
t0 = time.monotonic()
try:
    call("/api/motors/set_mode/enabled")
    goto(0, 4.0)                                   # a slow lift from the sleep pose, no wake animation
    call("/api/apps/stop-current-app")             # the stock app would fight for the head
    time.sleep(1.5)
    for step, yaw in enumerate(STEPS_DEG):
        goto(yaw, MOVE_S)
        end = time.monotonic() + DWELL_S
        while time.monotonic() < end:
            doa = call("/api/state/doa", method="GET") or {}
            full = call("/api/state/full", method="GET") or {}
            if "angle" in doa and "head_pose" in full:
                rows.append([round(time.monotonic() - t0, 2), step, yaw, round(math.degrees(full["head_pose"]["yaw"]), 1),
                             round(math.degrees(full["body_yaw"]), 1), round(math.degrees(doa["angle"]), 1), 1 if doa.get("speech_detected") else 0])
            time.sleep(0.2)
finally:
    goto(0, MOVE_S)
    call("/api/move/play/goto_sleep")
    time.sleep(4.0)
    call("/api/motors/set_mode/disabled")
print(json.dumps({"rows": rows}))
PY
rc=$?
pkill -P "$SAY" 2>/dev/null
kill "$SAY" 2>/dev/null
# Start the kit again whatever happened, and say so.
[ "$rc" = 42 ] || "${SSH[@]}" -f "pollen@$HOST" 'cd ~/maipai-agent; nohup setsid bash run.sh >/tmp/run.out 2>&1 </dev/null &'
sleep 6
AGENT_UP="$("${SSH[@]}" "pollen@$HOST" 'ps -eo args | grep -c "[k]it_service.py"' 2>/dev/null || echo 0)"
[ "$rc" = 42 ] && { echo "FAIL robot-doa-frame: the robot woke just as the test began, so the kit was left alone. Run this again while it sleeps."; exit 1; }
[ "$rc" = 0 ] || { echo "FAIL robot-doa-frame: the driver did not finish on the robot (exit $rc). kit processes now: $AGENT_UP. The lines above marked robot: say why; run it again once the robot has been asleep for a minute."; exit 1; }

python3 -I - "$RAW" "$AGENT_UP" <<'PY'
import json
import statistics
import sys
sys.path.insert(0, "scripts/robot")
import result

rows = json.load(open(sys.argv[1]))["rows"]
with open(".runs/robot-doa-frame.tsv", "w") as out:
    out.write("t\tstep\tcommanded_yaw\thead_yaw\tbody_yaw\tangle_deg\tspeech\n")
    for row in rows:
        out.write("\t".join(str(v) for v in row) + "\n")
measured, ok = [], True
points = []
for step in sorted({row[1] for row in rows}):
    heard = [row for row in rows if row[1] == step and row[6] == 1]
    if len(heard) >= 5:
        head = statistics.median(row[3] for row in heard)
        angle = statistics.median(row[5] for row in heard)
        points.append((head, angle))
        print("  robot: stop %d head %.1f body %.1f angle median %.1f (%d speech readings)" % (step, head, statistics.median(row[4] for row in heard), angle, len(heard)))
    else:
        print("  robot: stop %d had only %d speech readings, left out" % (step, len(heard)))
measured.append(("stops_with_speech", len(points)))
body_span = round(max((abs(row[4]) for row in rows), default=0.0), 1)
measured.append(("body_yaw_max_deg", body_span))
if len(points) >= 5 and len({round(p[0] / 20) for p in points}) >= 3:
    mean_h = sum(p[0] for p in points) / len(points)
    mean_a = sum(p[1] for p in points) / len(points)
    slope = sum((h - mean_h) * (a - mean_a) for h, a in points) / sum((h - mean_h) ** 2 for h, _ in points)
    frame = "head" if abs(slope) >= 0.7 else "body" if abs(slope) <= 0.3 else "unclear"
    measured += [("slope_angle_per_head_deg", round(slope, 2)), ("frame", frame)]
    ok &= frame != "unclear" and body_span < 8.0
else:
    measured.append(("frame", "not_measured"))
    ok = False
kit_up = sys.argv[2].strip() not in ("", "0")
measured.append(("kit_restarted", str(kit_up).lower()))
ok &= kit_up
want = ["stops_with_speech>=5", "body_yaw_max_deg<8", "slope near -1 or +1 (head) or near 0 (body)", "kit_restarted=true"]
result.record(result.line("PASS" if ok else "FAIL", "robot-doa-frame", "doa-frame", "daemon", "robot", measured, want), "robot-doa-frame")
sys.exit(0 if ok else 1)
PY
