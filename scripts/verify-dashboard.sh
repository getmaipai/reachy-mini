#!/usr/bin/env bash
# Intent: prove the dashboard serves, shows the real robot's state, and renders its page.
# Usage: bash scripts/verify.sh dashboard   (needs `bash scripts/dashboard-run.sh start` and the robot)
# state_matches_daemon: the dashboard's head pitch is within 0.15 rad of the daemon's own reading. page_renders: the page has a title and its script references load (200).
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
ADDR="${MAIPAI_DASHBOARD_HOST:-$(ifconfig | awk '/inet (10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[01])\.)/{print $2; exit}')}"
URL="http://$ADDR:${MAIPAI_DASHBOARD_PORT:-8650}"
KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
SSH=(ssh -o ConnectTimeout=8 -o BatchMode=yes)
[ -f "$KEY" ] && SSH+=(-i "$KEY" -o IdentitiesOnly=yes)
HTTP="$(curl -s -m5 -o "${TMPDIR:-/tmp}/dash.html" -w '%{http_code}' "$URL/")"
for _ in $(seq 20); do   # the state feed needs a few seconds after the dashboard starts
  DASH="$(curl -s -m5 "$URL/api/state")"
  case "$DASH" in *'"connected": true'*) break ;; esac
  /bin/sleep 1
done
DAEMON="$("${SSH[@]}" "pollen@${MAIPAI_REACHY_DAEMON_HOST:-reachy-mini.local}" 'curl -s -m5 localhost:8000/api/state/full' 2>/dev/null)"
python3 -I - "$HTTP" "$DASH" "$DAEMON" "${TMPDIR:-/tmp}/dash.html" "$URL" <<'PY'
import json
import re
import sys
import urllib.request
sys.path.insert(0, "scripts/robot")
import result
http, dash, daemon, page, url = sys.argv[1:6]
match = 0
try:
    a = json.loads(dash)["head_pose"]["pitch"]
    b = json.loads(daemon)["head_pose"]["pitch"]
    match = int(json.loads(dash).get("connected") is True and abs(a - b) <= 0.15)
except (ValueError, KeyError, TypeError):
    pass
html = open(page, encoding="utf-8", errors="ignore").read()
refs = re.findall(r'(?:src|href)="(/[^"]+\.(?:js|css))"', html)
loaded = all(urllib.request.urlopen(url + r, timeout=5).status == 200 for r in refs) if refs or "<script" in html else False
renders = int("<title>" in html and loaded)
ok = http == "200" and match == 1 and renders == 1
text = result.line("PASS" if ok else "FAIL", "dashboard", 26, "none", "host",
                   [("http", http), ("state_matches_daemon", match), ("page_renders", renders)],
                   ["http=200", "state_matches_daemon=1", "page_renders=1"])
result.record(text, "dashboard")
sys.exit(0 if ok else 1)
PY
