#!/bin/bash
# Intent: turn Pollen's usage telemetry (PostHog) off through the daemon's own API, and confirm it in daemon_config.json.
# Usage: 10-telemetry-off.sh apply | undo | pre-deploy | post-deploy   (run by agent-deploy.sh)
# apply sets telemetry off and checks the daemon agrees; undo puts back Pollen's default (on). Re-running either is safe.
# Placement: Reachy-only body hook. Upstream: none.
API="${TELEMETRY_API:-http://127.0.0.1:8000/api/telemetry}"
WAIT_S="${TELEMETRY_WAIT_S:-60}"     # an install that just restarted the daemon gets this long for it to answer again
CONFIG="$HOME/.config/reachy_mini/daemon_config.json"

state() { curl -s -m 5 "$API" | python3 -c 'import json,sys; print(str(json.load(sys.stdin)["enabled"]).lower())' 2>/dev/null; }
wait_for_daemon() { local end=$((SECONDS + WAIT_S)); until [ -n "$(state)" ]; do [ "$SECONDS" -ge "$end" ] && return 1; sleep 1; done; }
set_to() {  # set_to true|false
  wait_for_daemon || { echo "telemetry: the daemon did not answer within $WAIT_S s. Check that the daemon runs (curl $API), then run the install again." >&2; return 1; }
  curl -s -m 8 -X PUT -H 'Content-Type: application/json' -d "{\"enabled\": $1}" "$API" >/dev/null
  [ "$(state)" = "$1" ] || { echo "telemetry: the daemon did not accept enabled=$1. Check that the daemon runs (curl $API)." >&2; return 1; }
}

case "${1:-}" in
  apply)
    set_to false || exit 1
    grep -q '"telemetry_enabled": false' "$CONFIG" 2>/dev/null || { echo "telemetry: daemon_config.json does not say telemetry_enabled false. Check $CONFIG." >&2; exit 1; }
    echo "telemetry: off"
    ;;
  undo) set_to true && echo "telemetry: back to Pollen's default (on)" ;;
  pre-deploy|post-deploy) exit 0 ;;
  *) echo "usage: 10-telemetry-off.sh apply|undo|pre-deploy|post-deploy" >&2; exit 2 ;;
esac
