#!/usr/bin/env bash
# Intent: prove the body agent answers from the brain computer: health, a look, one short spoken clip and the wake-event list, each within its time.
# Usage: bash scripts/verify.sh robot-agent   (about 1 minute; needs the robot with AGENT_BODY_API=1; the robot says "Hi there." once)
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
HOST="${MAIPAI_ROBOT_IP:-reachy-mini.local}"
KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
python3 -I - "$HOST" "$KEY" <<'PY'
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, "scripts/robot")
import result

host, key = sys.argv[1], sys.argv[2]
base = f"http://{host}:8780"


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data, method=method, headers={"Content-Type": "application/json"})
    t = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read()), (time.monotonic() - t) * 1000
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}"), (time.monotonic() - t) * 1000


m, ok, why = {}, True, ""
try:
    s, health, ms = call("GET", "/health")
    m["health_ms"] = round(ms)
    m["agent_rss_mb"] = health.get("rss_mb")
    s_look, body_look, ms = call("POST", "/look", {"name": "happy"})
    m["look_ms"] = round(ms)
    eyes_present = bool(health.get("eyes"))
    s_bad, _, _ = call("POST", "/look", {"name": "Not A Name"})
    s_clip, _, ms = call("POST", "/clip", {"name": "hello"})
    m["clip_ms"] = round(ms)
    s_wake, wake, ms = call("GET", "/wake-events?since=0")
    m["wake_event_ms"] = round(ms)
    checks = {
        "health": s == 200 and "rss_mb" in health,
        "look": (s_look == 200) if eyes_present else (s_look == 409),   # no eyes board: the agent says so instead of pretending
        "bad_name_400": s_bad == 400,
        "clip": s_clip == 200,
        "wake_list": s_wake == 200 and "events" in wake,
        "look_ms": m["look_ms"] <= 100,
        "clip_ms": m["clip_ms"] <= 300,
        "wake_event_ms": m["wake_event_ms"] <= 200,
        "rss": (m["agent_rss_mb"] or 0) <= 48 or m["agent_rss_mb"] == 0,
    }
    ok = all(checks.values())
    why = "" if ok else " first_fail=" + ",".join(k for k, v in checks.items() if not v)
    m["eyes_present"] = int(eyes_present)
except Exception as exc:  # a proof reports instead of crashing
    ok, why = False, " first_fail=" + (type(exc).__name__ + ":" + str(exc)).replace(" ", "_")[:90]
text = result.line("PASS" if ok else "FAIL", "robot-agent", 14, "none", "spark", sorted(m.items()), ["look_ms<=100", "clip_ms<=300", "wake_event_ms<=200", "agent_rss_mb<=48"])
result.record(text + why, "robot-agent")
sys.exit(0 if ok else 1)
PY
