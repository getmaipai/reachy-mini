#!/usr/bin/env bash
# Intent: prove Pollen's app can be pointed at the hosted service (Stock) and answers 3 typed turns, and that nothing switches on its own.
# Usage: bash scripts/verify.sh app-endpoint   (needs the robot awake; AGENT_SSH_KEY is not used: the app's port 7860 answers this computer)
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
ROBOT="${MAIPAI_ROBOT_HOST:-reachy-mini.local}"
PY=host/.venv/bin/python; [ -x "$PY" ] || PY=python3
PYTHONPATH=host:scripts/robot "$PY" -I - "$ROBOT" <<'PY'
import sys
sys.path.insert(0, "host")
sys.path.insert(0, "scripts/robot")
import endpoint_turns as et
import result
from maipai_body.bodies.reachy_mini import app_endpoint as ae
robot = sys.argv[1]
if et.quiet_window_active():
    print("app-endpoint: BLOCKED, the owner's quiet window is on (or starts within 8 minutes). Run this after it ends; the end time is in ~/.local/state/reachy-quiet-until.")
    sys.exit(3)
try:
  with et.quiet(robot):
    et.ensure_app(robot)
    secs, now = et.switch(robot, "hosted")
    n = et.replies(robot, 3) if now == "hosted" else 0
    st = ae.status(robot)
    ok = now == "hosted" and n == 3 and st["auto_switch"] == 0 and st["endpoint"] == "hosted"
    measured = [("endpoint", now), ("replies", n), ("switch_s", secs), ("auto_switch", st["auto_switch"])]
    err = ""
except ae.AppEndpointError as exc:
    ok, measured, err = False, [("endpoint", "unknown"), ("replies", 0), ("auto_switch", 0)], " first_fail=" + str(exc)[:80].replace(" ", "_")
text = result.line("PASS" if ok else "FAIL", "app-endpoint", 12, "stock", "robot", measured, ["endpoint=hosted", "replies=3", "auto_switch=0"])
result.record(text + err, "app-endpoint")
sys.exit(0 if ok else 1)
PY
