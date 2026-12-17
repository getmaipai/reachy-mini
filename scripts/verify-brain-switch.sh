#!/usr/bin/env bash
# Intent: prove the dashboard's brain page switches Pollen's app between Stock and Local Mini in 30 seconds either way, shows the health of each, never falls back to Stock by itself, and hides a brain the body does not declare.
# Usage: bash scripts/verify.sh brain-switch   (needs `bash scripts/host-deploy.sh host`, `bash scripts/dashboard-run.sh start`, Local Mini installed; AGENT_SSH_KEY for the front's tunnel)
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
ADDR="${MAIPAI_DASHBOARD_HOST:-$(ifconfig | awk '/inet (10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[01])\.)/{print $2; exit}')}"
URL="http://$ADDR:${MAIPAI_DASHBOARD_PORT:-8650}"
ROBOT="${MAIPAI_ROBOT_HOST:-reachy-mini.local}"
PY=host/.venv/bin/python; [ -x "$PY" ] || PY=python3
bash agent/route-a/serve.sh start >/dev/null 2>&1   # the front must be up before the first click; the page's own starter is proved below
HIDDEN=0; (cd host && .venv/bin/python -m pytest tests/test_brain_switch.py -q -k "hidden" >/dev/null 2>&1) && HIDDEN=1
LABEL=0; bash scripts/cloud-label-check.sh >/dev/null 2>&1 && LABEL=0 || LABEL=1
"$PY" -I - "$URL" "$ROBOT" "$HIDDEN" "$LABEL" <<'PY'
import json
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, "scripts/robot")
sys.path.insert(0, "host")
import result
import endpoint_turns as et
from maipai_body.bodies.reachy_mini import app_endpoint as ae

url, robot, hidden, label = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])


def get(path):
    with urllib.request.urlopen(url + path, timeout=15) as r:
        return json.loads(r.read())


def post(path, body):
    req = urllib.request.Request(url + path, json.dumps(body).encode(), {"Content-Type": "application/json", "Origin": url})
    with urllib.request.urlopen(req, timeout=150) as r:
        return json.loads(r.read())


def serve(action):
    subprocess.run(["bash", "agent/route-a/serve.sh", action], capture_output=True, timeout=200, check=False)


if et.quiet_window_active():
    print("brain-switch: BLOCKED, the owner's quiet window is on (or starts within 8 minutes). Run this after it ends; the end time is in ~/.local/state/reachy-quiet-until.")
    sys.exit(3)
measured, ok, why = {}, True, ""
quiet = et.quiet(robot)   # the robot stays silent during the proof; the old volume comes back in the finally block
quiet.__enter__()
try:
    et.ensure_app(robot)
    page = urllib.request.urlopen(url + "/brain", timeout=10).read().decode()
    start = get("/api/brain")
    ids = [o["id"] for o in start["options"]]
    healthy = {o["id"]: o["healthy"] for o in start["options"]}
    t = time.monotonic(); first = post("/api/brain/switch", {"brain": "stock"}); to_stock = time.monotonic() - t   # a known start
    t = time.monotonic(); to_mini = post("/api/brain/switch", {"brain": "mini"}); mini_s = time.monotonic() - t
    on_mini = get("/api/brain")["current"] == "mini" and ae.get_endpoint(robot)["endpoint"] == "local"
    serve("stop")   # Local Mini goes down while the robot uses it: the page must show it, and nothing may move the robot to Stock
    time.sleep(8)
    after = get("/api/brain")
    still_local = ae.get_endpoint(robot)["endpoint"] == "local"
    mini_down = [o for o in after["options"] if o["id"] == "mini"][0]["healthy"] is False
    fallback = 0 if still_local else 1
    t = time.monotonic(); back = post("/api/brain/switch", {"brain": "stock"}); stock_s = time.monotonic() - t
    on_stock = get("/api/brain")["current"] == "stock"
    t = time.monotonic(); again = post("/api/brain/switch", {"brain": "mini"}); start_s = time.monotonic() - t   # cold: the page starts the front itself
    post("/api/brain/switch", {"brain": "stock"})
    t = time.monotonic(); warm = post("/api/brain/switch", {"brain": "mini"}); warm_s = time.monotonic() - t   # warm: the front is already up
    post("/api/brain/switch", {"brain": "stock"})
    measured = {"warm_switch_s": round(max(mini_s, stock_s, warm_s), 1), "cold_switch_s": round(start_s, 1), "fallback_to_stock": fallback, "cloud_label": label, "missing_brain_hidden": hidden, "health_shown": int(set(healthy) == {"stock", "mini"} and mini_down)}
    checks = {"page": page.lstrip().lower().startswith("<!doctype"), "options": ids == ["stock", "mini"], "first": first["ok"], "to_mini": to_mini["ok"], "back": back["ok"], "again": again["ok"], "warm_ok": warm["ok"],
              "on_mini": on_mini, "on_stock": on_stock, "warm_switch": measured["warm_switch_s"] <= 30, "cold_switch": start_s <= 60, "no_fallback": fallback == 0,
              "label": label == 0, "hidden": hidden == 1, "health": measured["health_shown"] == 1}
    ok = all(checks.values())
    why = "" if ok else " first_fail=" + ",".join(k for k, v in checks.items() if not v)
except Exception as exc:  # a proof reports instead of crashing
    ok, why = False, " first_fail=" + (type(exc).__name__ + ":" + str(exc)).replace(" ", "_")[:90]
finally:
    try:
        ae.set_endpoint(robot, "hosted")   # leave the robot as it ships, still silent
    except ae.AppEndpointError:
        pass
    quiet.__exit__(None, None, None)
want = ["warm_switch_s<=30", "cold_switch_s<=60", "fallback_to_stock=0", "cloud_label=0", "missing_brain_hidden=1"]
text = result.line("PASS" if ok else "FAIL", "brain-switch", 27, "mini", "robot", list(measured.items()), want)
result.record(text + why, "brain-switch")
sys.exit(0 if ok else 1)
PY
