#!/usr/bin/env bash
# Intent: prove on the real robot that a face it has found keeps the head when a voice comes from somewhere else, and that the head turns again once the face is gone.
# Usage: bash scripts/verify.sh robot-hold   (needs the robot asleep and a face in front of it: a person, a printed face or a face on a screen)
#   HOLD_NO_FACE=1  for a dark or empty room: passes when a voice turns the head with no face in view, and says the hold part was not run.
#   HOLD_FACE_IMAGE=/abs/face.png  shows that picture on this Mac's screen for the first part and closes it for the second, so the "face gone" half runs too.
# It stops the kit for the run (holding its lock), wakes the robot, runs ~/maipai-agent/home_body.py with Home replaced by a local sink that keeps the camera
# frames, and sends the same turn_to command the Home client sends for a voice 70 degrees away. Evidence: the daemon's face finder, the head pose ten times a
# second (.runs/robot-hold-pose.tsv) and one camera frame (.runs/robot-hold-frame.jpg). The voice is the command, not a sound: the microphone is not involved.
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
HOST="${MAIPAI_ROBOT_HOST:-reachy-mini.local}"
SSH=(ssh -o ConnectTimeout=10 -o BatchMode=yes)
[ -f "$KEY" ] && SSH+=(-i "$KEY" -o IdentitiesOnly=yes)
mkdir -p .runs
RAW=".runs/robot-hold-raw.json"
IMAGE="${HOLD_FACE_IMAGE:-}"
[ -z "$IMAGE" ] || [ -f "$IMAGE" ] || { echo "FAIL robot-hold: HOLD_FACE_IMAGE is not a file: $IMAGE. Give the full path of a picture of a face."; exit 1; }

"${SSH[@]}" "pollen@$HOST" 'test -f ~/maipai-agent/home_hold.py' || { echo "FAIL robot-hold: home_hold.py is not on the robot (or the robot cannot be reached). Deploy first: bash scripts/agent-deploy.sh"; exit 1; }
# Asleep means all three: no body helper, motors off, and the kit's last wake or sleep line is a sleep. A wake in progress has the motors on
# before the body helper starts, so the helper alone is not enough.
ASLEEP='! pgrep -f "maipai-agent/home_bod[y].py" >/dev/null && curl -s -m3 localhost:8000/api/state/full | grep -q "\"control_mode\":\"disabled\"" && ! grep -a "waking up\|going to sleep\|service start" ~/maipai-agent/agent.log | tail -1 | grep -q "waking up"'
"${SSH[@]}" "pollen@$HOST" "$ASLEEP" || { echo "FAIL robot-hold: the robot is awake or waking. Run this while it sleeps, so nobody is cut off."; exit 1; }
QL=""
if [ -n "$IMAGE" ]; then
  caffeinate -u -t 120 &
  qlmanage -p "$IMAGE" >/dev/null 2>&1 &
  QL=$!
  ( sleep 52; kill "$QL" 2>/dev/null ) &        # the driver has checked the hold by then; it waits for the face to go before the second turn
fi
"${SSH[@]}" "pollen@$HOST" "$ASLEEP"' || exit 42; for p in $(pgrep -f "^flock -w 30 /tmp/maipai-agent.lock") $(pgrep -f "^/home/pollen/maipai-agent/.venv/bin/python"); do kill $p; done; sleep 2; cat > /tmp/maipai-hold-driver.py; flock -w 20 /tmp/maipai-agent.lock python3 /tmp/maipai-hold-driver.py 2>/tmp/maipai-hold-driver.err; rc=$?; [ $rc = 0 ] || { echo "robot: driver exit $rc; with no traceback below, the kit lock was still held after 20 s" >&2; tail -5 /tmp/maipai-hold-driver.err >&2; }; rm -f /tmp/maipai-hold-driver.py; exit $rc' > "$RAW" <<'PY'
import base64
import http.server
import json
import math
import os
import subprocess
import threading
import time
import urllib.request

API = "http://127.0.0.1:8000"
KIT = os.path.expanduser("~/maipai-agent")
SINK_PORT = 8799
frames = []                 # (seconds since start, jpeg bytes): what the body helper would have sent to Home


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


def face():
    try:
        with urllib.request.urlopen(API + "/api/media/tracking/face", timeout=1.0) as response:
            return 1 if json.loads(response.read())["face_target"]["detected"] is True else 0
    except Exception:
        return 0


class Sink(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        data = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        if data[:2] == b"\xff\xd8":
            frames.append((round(time.monotonic() - t0, 2), data))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"{}")

    do_GET = do_POST

    def log_message(self, *_args):
        pass


rows, events, stop = [], [], threading.Event()
t0 = time.monotonic()
server = http.server.ThreadingHTTPServer(("127.0.0.1", SINK_PORT), Sink)
threading.Thread(target=server.serve_forever, daemon=True).start()
post("/api/motors/set_mode/enabled")
post("/api/media/acquire")
post("/api/move/play/wake_up")
time.sleep(4.0)
post("/api/apps/stop-current-app")         # the daemon starts the stock app when the head lifts; it would fight for the head, so stop it as the kit does
time.sleep(2.0)
err = open("/tmp/maipai-hold-body.log", "w")
body = subprocess.Popen(["/venvs/apps_venv/bin/python", "-u", os.path.join(KIT, "home_body.py")], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                        stderr=err, text=True, bufsize=1, cwd=KIT, env=dict(os.environ, AGENT_HOME_URL=f"http://127.0.0.1:{SINK_PORT}", AGENT_HOME_COOKIE="none"))
t0 = time.monotonic()


def sample():
    while not stop.is_set():
        try:
            rows.append([round(time.monotonic() - t0, 2)] + pose() + [face()])
        except Exception:
            pass
        time.sleep(0.1)


def send(item, label=None):
    body.stdin.write(json.dumps(item) + "\n")
    body.stdin.flush()
    mark(label)


def mark(label):
    if label:
        events.append([round(time.monotonic() - t0, 2), label])


def until(t):
    time.sleep(max(0.0, t0 + t - time.monotonic()))


def face_gone(limit_s, need_s):
    """True once the finder has seen no face for need_s in a row, within limit_s."""
    deadline, clear_since = time.monotonic() + limit_s, None
    while time.monotonic() < deadline:
        if face():
            clear_since = None
        elif clear_since is None:
            clear_since = time.monotonic()
        elif time.monotonic() - clear_since >= need_s:
            return True
        time.sleep(0.2)
    return False


threading.Thread(target=sample, daemon=True).start()
try:
    send({"command": "listening"})
    until(25.0)                                       # the helper starts, looks around once and settles on the face if there is one
    looks = []
    for _ in range(10):
        looks.append(face())
        time.sleep(0.3)
    yaw0 = pose()[0]
    target = yaw0 + 70.0 if yaw0 <= 40.0 else yaw0 - 70.0
    events.append([round(time.monotonic() - t0, 2), "face_check:%d:%.1f:%.1f" % (sum(looks), yaw0, target)])
    if sum(looks) >= 6:
        send({"command": "turn_to", "yaw": target}, "turn_held")      # a voice 70 degrees away, as the Home client would send it
        time.sleep(4.0)
        send({"command": "turn_to", "yaw": target}, "turn_held_again")  # a loudspeaker keeps talking
        time.sleep(3.0)
        if face_gone(45.0, 6.0):                      # longer than HOLD_LOST_S, so the hold has ended
            mark("face_lost")
            send({"command": "turn_to", "yaw": target}, "turn_free")
            time.sleep(5.0)
        else:
            mark("face_stayed")
    else:
        send({"command": "turn_to", "yaw": target}, "turn_noface")    # nobody in view: the voice must still turn the head
        time.sleep(5.0)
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
log = [line.rstrip() for line in open("/tmp/maipai-hold-body.log", errors="replace") if "turn:" in line or "search:" in line or "wake look" in line or "scene upload" in line or "Traceback" in line or "Error" in line or "failed" in line]
held_at = next((t for t, label in events if label == "turn_held"), None)
frame = None
if frames:
    near = [item for item in frames if held_at is None or item[0] >= held_at - 8.0]
    frame = (near or frames)[0]
print(json.dumps({"rows": rows, "events": events, "log": log, "frame_t": frame[0] if frame else None,
                  "frame": base64.b64encode(frame[1]).decode() if frame else None, "frames": len(frames)}))
PY
rc=$?
[ -n "$QL" ] && kill "$QL" 2>/dev/null
# Start the kit again whatever happened, and say so.
[ "$rc" = 42 ] || "${SSH[@]}" -f "pollen@$HOST" 'cd ~/maipai-agent; nohup setsid bash run.sh >/tmp/run.out 2>&1 </dev/null &'
sleep 6
AGENT_UP="$("${SSH[@]}" "pollen@$HOST" 'ps -eo args | grep -c "[k]it_service.py"' 2>/dev/null || echo 0)"
[ "$rc" = 42 ] && { echo "FAIL robot-hold: the robot woke just as the test began, so the kit was left alone. Run this again while it sleeps."; exit 1; }
[ "$rc" = 0 ] || { echo "FAIL robot-hold: the driver did not finish on the robot (exit $rc). kit processes now: $AGENT_UP. The lines above marked robot: say why; run it again once the robot has been asleep for a minute."; exit 1; }

python3 -I - "$RAW" "$AGENT_UP" "${IMAGE:-none}" "${HOLD_NO_FACE:+noface}" <<'PY'
import base64
import json
import sys
sys.path.insert(0, "scripts/robot")
import result

data = json.load(open(sys.argv[1]))
rows, log = data["rows"], data["log"]
events = dict((label.split(":")[0], (t, label)) for t, label in data["events"])
with open(".runs/robot-hold-pose.tsv", "w") as out:
    out.write("t\tyaw\tpitch\troll\tbody_yaw\tface\n")
    for row in rows:
        out.write("\t".join(str(v) for v in row) + "\n")
if data.get("frame"):
    with open(".runs/robot-hold-frame.jpg", "wb") as out:
        out.write(base64.b64decode(data["frame"]))


def window(start, seconds):
    return [row for row in rows if start <= row[0] <= start + seconds]


measured, ok = [], True
try:
    _, check = events["face_check"]
    looks, yaw0, target = int(check.split(":")[1]), float(check.split(":")[2]), float(check.split(":")[3])
    measured += [("face_looks_of_10", looks), ("yaw_before_deg", yaw0), ("voice_at_deg", target)]
    noface_only = len(sys.argv) > 4 and sys.argv[4] == "noface"
    if "turn_noface" in events:
        seen = window(events["turn_noface"][0], 5.0)
        moved = round(max(abs(row[1] - yaw0) for row in seen), 1)
        measured += [("no_face_turn_deg", moved), ("hold_part", "not_run")]
        ok &= noface_only and moved >= 40.0 and any("turn: head" in line for line in log)
    elif "turn_held" in events:
        seen = window(events["turn_held"][0], 7.0)
        drift = round(max(abs(row[1] - yaw0) for row in seen), 1)
        refused = sum(1 for line in log if "turn: skipped (holding a face)" in line)
        measured += [("held_yaw_drift_deg", drift), ("turns_refused", refused), ("face_share_while_held", round(sum(row[5] for row in seen) / max(1, len(seen)), 2))]
        ok &= drift < 12.0 and refused >= 2
    else:
        ok = False
    ok &= looks >= 6 or noface_only
    if "turn_free" in events:
        seen = window(events["turn_free"][0], 5.0)
        moved = round(max(abs(row[1] - yaw0) for row in seen), 1)
        measured += [("face_gone", "true"), ("free_turn_deg", moved)]
        ok &= moved >= 40.0 and any("turn: head" in line for line in log)
    elif "turn_held" in events:
        measured.append(("face_gone", "false"))
        if sys.argv[3:] and sys.argv[3] != "none":
            ok = False                                  # the picture was closed, so the face should have gone
    measured += [("camera_frames", data.get("frames", 0)), ("frame_t_s", data.get("frame_t"))]
except Exception as exc:
    measured.append(("error", type(exc).__name__))
    ok = False
kit_up = sys.argv[2].strip() not in ("", "0")
measured.append(("kit_restarted", str(kit_up).lower()))
ok &= kit_up
for line in log:
    print("  robot: " + line)
want = ["face_looks_of_10>=6", "held_yaw_drift_deg<12", "turns_refused>=2", "free_turn_deg>=40 when the face is taken away", "kit_restarted=true"]
result.record(result.line("PASS" if ok else "FAIL", "robot-hold", "face-hold", "home", "robot", measured, want), "robot-hold")
sys.exit(0 if ok else 1)
PY
