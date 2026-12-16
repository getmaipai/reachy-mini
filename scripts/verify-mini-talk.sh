#!/usr/bin/env bash
# Intent: prove Local Mini talks through Pollen's app with the egress guard closed: 5 typed turns answered, the answer wait timed, and the app reconnects after the front is stopped for 20 s.
# Usage: bash scripts/verify.sh mini-talk   (about 3 minutes; needs spark/system/50-egress.sh applied in closed mode and Local Mini installed)
# The volume is held at 3 for the run (silent) and put back; the app ends on Stock. Not covered here: 10 idle replies (self-cuts) and the emotion table; those stay open.
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
ROBOT="${MAIPAI_ROBOT_IP:-reachy-mini.local}"
PY=host/.venv/bin/python; [ -x "$PY" ] || PY=python3
bash spark/route-a/serve.sh start >/dev/null 2>&1
"$PY" -I - "$ROBOT" <<'PY'
import statistics
import subprocess
import sys
import time

sys.path[:0] = ["scripts/robot", "host"]
import endpoint_turns as et
import result
from maipai_body.bodies.reachy_mini import app_endpoint as ae

robot = sys.argv[1]
if et.quiet_window_active():
    print("mini-talk: BLOCKED, the owner's quiet window is on. Run this after it ends.")
    sys.exit(3)
m, ok, why = {}, True, ""


def turn(text, wait_s=45):
    before = len(ae._call(robot, "conversation.history", {})["events"])
    t = time.monotonic()
    ae._call(robot, "conversation.say", {"text": text})
    while time.monotonic() - t < wait_s:
        time.sleep(0.5)
        new = ae._call(robot, "conversation.history", {})["events"][before:]
        lines = [e["params"]["text"] for e in new if e["method"] == "conversation.transcript" and e["params"].get("role") == "assistant" and e["params"].get("final")]
        if lines:
            return (time.monotonic() - t, lines[-1])
    return (None, "")


q = et.quiet(robot)
q.__enter__()
try:
    et.ensure_app(robot)
    s, now = et.switch(robot, "local")
    m["switch_s"] = s
    waits, good = [], 0
    for text in (list(et.QUESTIONS) + ["What day comes after Monday?", "Tell me a one word greeting."])[:5]:
        w, line = turn(text)
        if w is not None and "trouble responding" not in line.lower() and line.strip():
            good += 1
            waits.append(w)
        else:
            m.setdefault("bad", []).append((text[:20], w, line[:60]))
        time.sleep(4)
    m["turns"] = f"{good}/5"
    m["wait_p50_s"] = round(statistics.median(waits), 1) if waits else None
    subprocess.run(["bash", "spark/route-a/serve.sh", "stop"], capture_output=True, timeout=120, check=False)
    down = False
    for _ in range(30):   # the app notices the stopped front within a few seconds; it must report it, or this proof measures nothing
        time.sleep(1)
        if not ae._call(robot, "conversation.status", {}).get("backend_connected"):
            down = True
            break
    m["saw_down"] = int(down)
    time.sleep(20)
    subprocess.run(["bash", "spark/route-a/serve.sh", "start"], capture_output=True, timeout=120, check=False)
    rec = et.connected(robot, 60) if down else None
    m["reconnect_s"] = rec
    still_local = ae.get_endpoint(robot)["endpoint"] == "local"
    checks = {"saw_down": down, "turns": good == 5, "wait_p50": bool(waits) and m["wait_p50_s"] <= 4.0, "reconnect": rec is not None and rec <= 35, "stayed_local": still_local}
    ok = all(checks.values())
    why = "" if ok else " first_fail=" + ",".join(k for k, v in checks.items() if not v)
except Exception as exc:  # a proof reports instead of crashing
    ok, why = False, " first_fail=" + (type(exc).__name__ + ":" + str(exc)).replace(" ", "_")[:90]
finally:
    try:
        ae.set_endpoint(robot, "hosted")
    except Exception:
        pass
    q.__exit__(None, None, None)
text = result.line("PASS" if ok else "FAIL", "mini-talk", 17, "mini", "host", sorted((k, v) for k, v in m.items() if v is not None and k != "bad"), ["turns=5/5", "reconnect_s<=35", "wait_p50_s<=4.0"])
result.record(text + why, "mini-talk")
print("bad turns:", m.get("bad"))
sys.exit(0 if ok else 1)
PY
