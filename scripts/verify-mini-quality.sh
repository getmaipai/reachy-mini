#!/usr/bin/env bash
# Intent: prove Local Mini answers what was asked: 12 spoken prompts (after three turns that got one repeated answer) get distinct, relevant replies, first audio in under 3 s. Silent: the robot is not involved.
# Usage: bash scripts/verify.sh mini-quality   (starts the front and the request shaper if needed; reports their memory)
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
BASE="${MAIPAI_REACHY_HOST_DIR:-$HOME/.local/share/maipai-reachy-host}/route-a"
PY="$BASE/venv/bin/python"
bash agent/route-a/serve.sh start >/dev/null 2>&1 || bash agent/route-a/serve.sh start 2>&1 | tail -3
OUT="$("$PY" scripts/robot/mini_quality.py 2>&1 | tail -1)"
RSS_KB=0
for n in front shape llm; do
  PID="$(cat "$BASE/run/$n.pid" 2>/dev/null)"
  KB="$(ps -o rss= -p "${PID:-0}" 2>/dev/null | tr -d ' ')"; RSS_KB=$((RSS_KB + ${KB:-0}))
done
PYTHONPATH=scripts/robot python3 -I - "$OUT" "$RSS_KB" <<'PY'
import json, sys
sys.path.insert(0, "scripts/robot")
import result
try:
    d = json.loads(sys.argv[1])
except ValueError:
    d = {"error": sys.argv[1][:100]}
rss = round(int(sys.argv[2]) / 1048576, 2)
ok = d.get("distinct_relevant") == 12 and (d.get("first_audio_p95_s") or 99) < 3
measured = [("distinct_relevant", d.get("distinct_relevant", 0)), ("of", 12), ("first_audio_p95_s", d.get("first_audio_p95_s")), ("resident_gb", rss)]
text = result.line("PASS" if ok else "FAIL", "mini-quality", 15, "mini", "host", measured, ["distinct_relevant=12", "first_audio_p95_s<3"])
result.record(text + ("" if ok else " first_fail=" + str(d.get("fails", d.get("error")))[:120].replace(" ", "_")), "mini-quality")
sys.exit(0 if ok else 1)
PY
