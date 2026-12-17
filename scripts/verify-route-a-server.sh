#!/usr/bin/env bash
# Intent: prove the interim front answers a recorded question with audio, echoes all 17 tools, keeps nothing outside the home open, and report its memory.
# Usage: bash scripts/verify.sh route-a-server   (starts the front if needed; the first run downloads speech models, then it restarts offline)
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
BASE="${MAIPAI_REACHY_HOST_DIR:-$HOME/.local/share/maipai-reachy-host}/route-a"
PY="$BASE/venv/bin/python"
bash agent/route-a/serve.sh start >/dev/null 2>&1 || bash agent/route-a/serve.sh start 2>&1 | tail -3
if [ ! -f "$BASE/warm" ]; then   # first run: models are cached now, so go offline from here on
  "$PY" scripts/robot/realtime_probe.py >/dev/null 2>&1 && touch "$BASE/warm"
  bash agent/route-a/serve.sh stop >/dev/null 2>&1; bash agent/route-a/serve.sh start >/dev/null 2>&1
fi
PID="$(cat "$BASE/run/front.pid" 2>/dev/null)"
OUT="$("$PY" scripts/robot/realtime_probe.py 2>&1 | tail -1)"
RSS_KB="$(ps -o rss= -p "${PID:-0}" 2>/dev/null | tr -d ' ')"
NONLAN="$(lsof -nP -a -p "${PID:-0}" -iTCP -sTCP:ESTABLISHED 2>/dev/null | awk 'NR>1{print $9}' | sed 's/.*->//; s/:[0-9]*$//' | grep -v -E '^(127\.|10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[01])\.|\[?(::1|fe80))' | grep -c .)"
python3 -I - "$OUT" "${RSS_KB:-0}" "$NONLAN" <<'PY'
import json
import sys
sys.path.insert(0, "scripts/robot")
import result
raw, rss_kb, nonlan = sys.argv[1], int(sys.argv[2] or 0), int(sys.argv[3])
try:
    d = json.loads(raw)
except ValueError:
    d = {"error": raw[:120]}
rss_gb = round(rss_kb / 1048576, 2)
ok = "error" not in d and d.get("tools_echoed") == 17 and d.get("reply_audio_chunks", 0) > 0 and d.get("events_missing") == 0 and nonlan == 0
measured = [("tools_echoed", d.get("tools_echoed", 0)), ("reply_audio", 1 if d.get("reply_audio_chunks", 0) > 0 else 0), ("extra_rss_gb", rss_gb), ("non_lan", nonlan), ("events_missing", d.get("events_missing", "na")), ("first_audio_s", d.get("first_audio_s", "na"))]
want = ["tools_echoed=17", "reply_audio=1", "non_lan=0", "events_missing=0"]
text = result.line("PASS" if ok else "FAIL", "route-a-server", 10, "mini", "host", measured, want)
result.record(text + ("" if ok else " first_fail=" + str(d.get("error", d)).replace(" ", "_")[:100]), "route-a-server")
sys.exit(0 if ok else 1)
PY
