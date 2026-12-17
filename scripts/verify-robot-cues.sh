#!/usr/bin/env bash
# Intent: prove on the real robot that the Notice glance and the Offer tilt move the head as planned, by running the deployed body helper, sending it cues and reading the head pose ten times a second.
# Usage: bash scripts/verify.sh robot-cues   (needs the robot, asleep, in an empty spot: the head and body turn up to 45 degrees each way for about 50 seconds)
# It stops the kit for the run (holding its lock so cron cannot start it), wakes the robot, runs ~/maipai-agent/home_body.py with a dead Home address,
# sends: a notice at +40 degrees, an offer at -45 that nobody takes, an offer at +45 that is relaxed, and an offer while speaking. Then it puts the
# robot to sleep and starts the kit again. The pose rows are kept in .runs/robot-cues-pose.tsv. Home is not involved: the hub to robot leg is proven offline.
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
HOST="${MAIPAI_ROBOT_HOST:-reachy-mini.local}"
SSH=(ssh -o ConnectTimeout=10 -o BatchMode=yes)
[ -f "$KEY" ] && SSH+=(-i "$KEY" -o IdentitiesOnly=yes)
mkdir -p .runs
RAW=".runs/robot-cues-raw.json"

"${SSH[@]}" "pollen@$HOST" 'test -f ~/maipai-agent/home_gestures.py' || { echo "FAIL robot-cues: home_gestures.py is not on the robot (or the robot cannot be reached). Deploy first: bash scripts/agent-deploy.sh"; exit 1; }
# Asleep means all three: no body helper, motors off, and the kit's last wake or sleep line is a sleep. A wake in progress has the motors on
# before the body helper starts, so the helper alone is not enough (2026-12-15: this script cut two real wakes).
ASLEEP='! pgrep -f "maipai-agent/home_bod[y].py" >/dev/null && curl -s -m3 localhost:8000/api/state/full | grep -q "\"control_mode\":\"disabled\"" && ! grep -a "waking up\|going to sleep\|service start" ~/maipai-agent/agent.log | tail -1 | grep -q "waking up"'
"${SSH[@]}" "pollen@$HOST" "$ASLEEP" || { echo "FAIL robot-cues: the robot is awake or waking. Run this while it sleeps, so nobody is cut off."; exit 1; }
# Stop the kit by its exact interpreter path (never a pattern that matches this ssh command), then run the driver under the kit's own lock.
"${SSH[@]}" "pollen@$HOST" "$ASLEEP"' || exit 42; for p in $(pgrep -f "^flock -w 30 /tmp/maipai-agent.lock") $(pgrep -f "^/home/pollen/maipai-agent/.venv/bin/python"); do kill $p; done; sleep 2; cat > /tmp/maipai-cues-driver.py; flock -w 20 /tmp/maipai-agent.lock python3 /tmp/maipai-cues-driver.py; rc=$?; rm -f /tmp/maipai-cues-driver.py; exit $rc' > "$RAW" <<'PY'
import json
import math
import os
import subprocess
import threading
import time
import urllib.request

API = "http://127.0.0.1:8000"
KIT = os.path.expanduser("~/maipai-agent")


def post(path):
    try:
        request = urllib.request.Request(API + path, data=b"{}", method="POST", headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=30) as response:
            response.read()
        return True
    except Exception:
        return False


def pose():
    with urllib.request.urlopen(API + "/api/state/full", timeout=1.0) as response:
        full = json.loads(response.read())
    head = full["head_pose"]
    return [round(math.degrees(head[k]), 1) for k in ("yaw", "pitch", "roll")] + [round(math.degrees(full["body_yaw"]), 1)]


def bearing(yaw_deg):
    return math.pi / 2 - math.radians(yaw_deg)       # the room-frame direction Home would send for this head yaw


rows, events, stop = [], [], threading.Event()
post("/api/motors/set_mode/enabled")
post("/api/media/acquire")
post("/api/move/play/wake_up")
time.sleep(4.0)
post("/api/apps/stop-current-app")         # the daemon starts the stock app when the head lifts; it would fight for the head, so stop it as the kit does
time.sleep(2.0)
err = open("/tmp/maipai-cues-body.log", "w")
body = subprocess.Popen(["/venvs/apps_venv/bin/python", "-u", os.path.join(KIT, "home_body.py")], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                        stderr=err, text=True, bufsize=1, cwd=KIT, env=dict(os.environ, AGENT_HOME_URL="http://127.0.0.1:9", AGENT_HOME_COOKIE="none"))
t0 = time.monotonic()


def sample():
    while not stop.is_set():
        try:
            rows.append([round(time.monotonic() - t0, 2)] + pose())
        except Exception:
            pass
        time.sleep(0.1)


def send(item, label=None):
    body.stdin.write(json.dumps(item) + "\n")
    body.stdin.flush()
    if label:
        events.append([round(time.monotonic() - t0, 2), label])


def until(t):
    time.sleep(max(0.0, t0 + t - time.monotonic()))


threading.Thread(target=sample, daemon=True).start()
try:
    send({"command": "listening"})
    until(20.0)                                       # the helper starts, looks around once and settles
    send({"command": "cue", "cue": "notice", "bearing_rad": bearing(40.0)}, "notice")
    until(26.0)
    send({"command": "cue", "cue": "offer", "bearing_rad": bearing(-45.0)}, "offer_untaken")
    until(35.0)
    send({"command": "cue", "cue": "offer", "bearing_rad": bearing(45.0)}, "offer_taken")
    until(37.5)
    send({"command": "cue", "cue": "relax"}, "relax")
    until(43.0)
    send({"command": "speak"})
    send({"command": "cue", "cue": "offer", "bearing_rad": bearing(-45.0)}, "offer_while_speaking")
    until(45.0)
    send({"command": "listening"})
    send({"command": "quit"})
    body.wait(timeout=10)
except Exception as exc:
    events.append([round(time.monotonic() - t0, 2), "driver error: " + type(exc).__name__])
finally:
    stop.set()
    if body.poll() is None:
        body.terminate()
    err.close()
    post("/api/move/play/goto_sleep")
    time.sleep(4.0)
    post("/api/media/release")
log = [line.rstrip() for line in open("/tmp/maipai-cues-body.log", errors="replace") if "cue:" in line or "wake look" in line or "Traceback" in line or "Error" in line]
print(json.dumps({"rows": rows, "events": events, "log": log}))
PY
rc=$?
# Start the kit again whatever happened, and say so.
"${SSH[@]}" -f "pollen@$HOST" 'cd ~/maipai-agent; nohup setsid bash run.sh >/tmp/run.out 2>&1 </dev/null &'
sleep 6
AGENT_UP="$("${SSH[@]}" "pollen@$HOST" 'ps -eo args | grep -c "[k]it_service.py"' 2>/dev/null || echo 0)"
[ "$rc" = 42 ] && { echo "FAIL robot-cues: the robot woke just as the test began, so the kit was left alone. Run this again while it sleeps."; exit 1; }
[ "$rc" = 0 ] || { echo "FAIL robot-cues: the driver did not finish on the robot (exit $rc). kit processes now: $AGENT_UP. Read $RAW."; exit 1; }

python3 -I - "$RAW" "$AGENT_UP" <<'PY'
import json
import sys
sys.path.insert(0, "scripts/robot")
import result

data = json.load(open(sys.argv[1]))
rows, events, log = data["rows"], dict((label, t) for t, label in data["events"]), data["log"]
with open(".runs/robot-cues-pose.tsv", "w") as out:
    out.write("t\tyaw\tpitch\troll\tbody_yaw\n")
    for row in rows:
        out.write("\t".join(str(v) for v in row) + "\n")


def window(start, seconds):
    return [row for row in rows if start <= row[0] <= start + seconds]


def before(t):
    near = window(t - 1.0, 1.0)
    return near[-1] if near else None


def spread(values):
    return round(max(values) - min(values), 1) if values else None


measured, ok = [], True
try:
    # Notice: the head goes toward +40 and comes back; the body hardly moves.
    base = before(events["notice"])
    seen = window(events["notice"], 5.0)
    yaw_peak = round(max(row[1] for row in seen) - base[1], 1)
    yaw_end = round(seen[-1][1] - base[1], 1)
    body_move = spread([row[4] for row in seen])
    back = next((round(row[0] - events["notice"], 1) for row in seen if row[0] > events["notice"] + 1.0 and abs(row[1] - base[1]) < 8.0), None)
    measured += [("notice_yaw_peak_deg", yaw_peak), ("notice_yaw_end_deg", yaw_end), ("notice_body_move_deg", body_move), ("notice_back_s", back)]
    ok &= yaw_peak >= 20.0 and abs(yaw_end) < 10.0 and body_move < 8.0 and back is not None
    # Offer nobody takes: turn toward -45, roll held, then level and back.
    base = before(events["offer_untaken"])
    seen = window(events["offer_untaken"], 8.5)
    yaw_low = round(min(row[1] for row in seen), 1)                 # where the head points in the room; the wake look can leave it anywhere
    rolled = [row for row in seen if abs(row[3] - base[3]) >= 6.0]
    roll_peak = round(max((abs(row[3] - base[3]) for row in seen), default=0.0), 1)
    roll_held = round(rolled[-1][0] - rolled[0][0], 1) if rolled else 0.0
    roll_end = round(abs(seen[-1][3] - base[3]), 1)
    yaw_end = round(seen[-1][1] - yaw_low, 1)
    measured += [("offer_yaw_deg", yaw_low), ("offer_roll_peak_deg", roll_peak), ("offer_roll_held_s", roll_held), ("offer_roll_end_deg", roll_end), ("offer_yaw_end_deg", yaw_end)]
    ok &= abs(yaw_low + 45.0) <= 12.0 and roll_peak >= 6.0 and 1.2 <= roll_held <= 3.2 and roll_end < 4.0 and abs(yaw_end) < 12.0
    # Offer taken: relax levels the head early and the head stays on the person.
    base = before(events["offer_taken"])
    after = window(events["relax"], 5.0)
    level = next((round(row[0] - events["relax"], 1) for row in after if abs(row[3] - base[3]) < 4.0), None)
    stay = round(after[-1][1], 1)                                  # still on the person at +45, not back where it was
    measured += [("relax_level_s", level), ("relax_yaw_stays_deg", stay)]
    ok &= level is not None and level <= 1.5 and abs(stay - 45.0) <= 12.0
    # A cue while the robot speaks is refused.
    refused = any("cue: offer skipped (speaking)" in line for line in log)
    started = sum(1 for line in log if "started" in line)
    measured += [("refused_while_speaking", str(refused).lower()), ("cues_started", started)]
    ok &= refused and started == 4          # notice, two offers, relax
except Exception as exc:
    measured.append(("error", type(exc).__name__))
    ok = False
kit_up = sys.argv[2].strip() not in ("", "0")
measured.append(("kit_restarted", str(kit_up).lower()))
ok &= kit_up
for line in log:
    print("  robot: " + line)
want = ["notice_yaw_peak_deg>=20", "notice_back_s", "offer_roll_peak_deg>=6", "offer_roll_held_s=1.2..3.2", "relax_level_s<=1.5", "refused_while_speaking=true", "kit_restarted=true"]
result.record(result.line("PASS" if ok else "FAIL", "robot-cues", "talk-timing-3", "home", "robot", measured, want), "robot-cues")
sys.exit(0 if ok else 1)
PY
