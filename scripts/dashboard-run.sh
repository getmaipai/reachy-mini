#!/usr/bin/env bash
# Intent: start, stop or check the shared dashboard for the robot, from the deployed host release on this computer.
# Usage: bash scripts/dashboard-run.sh start | stop | status       (needs `bash scripts/host-deploy.sh host` first)
# It serves on this computer's LAN address (MAIPAI_DASHBOARD_HOST, default: the first private IPv4 address) and port 8650 (MAIPAI_DASHBOARD_PORT),
# and reads the robot at MAIPAI_REACHY_DAEMON_HOST (default reachy-mini.local). The robot's firewall must list this computer (slice 4).
# caffeinate keeps macOS from napping the process: a napping dashboard missed websocket keepalives and showed "body lost".
# Placement: Reachy-only body tooling. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
BASE="${MAIPAI_HOST_HOME:-$HOME/.local/share/maipai-reachy-host}"
PY="$BASE/current/venv/bin/python"
PORT="${MAIPAI_DASHBOARD_PORT:-8650}"
ADDR="${MAIPAI_DASHBOARD_HOST:-$(ifconfig | awk '/inet (10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[01])\.)/{print $2; exit}')}"
PID="$BASE/dashboard.pid"; LOG="$BASE/dashboard.log"
# The robot learns where this dashboard is through a file in its kit folder (agent/dashboard_link.py reads it for the Home check-in).
# DASHBOARD_SSH replaces ssh in tests. Same rule as Home: http or https, at most 200 characters, no sign-in in the address.
RHOST="${MAIPAI_REACHY_DAEMON_HOST:-reachy-mini.local}"
KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
rssh() { local k=(); [ -f "$KEY" ] && k=(-i "$KEY" -o IdentitiesOnly=yes); ${DASHBOARD_SSH:-ssh} -o ConnectTimeout=10 -o BatchMode=yes "${k[@]}" "pollen@$RHOST" "$@"; }
valid_url() { [ "${#1}" -le 200 ] && [[ "$1" =~ ^https?://[A-Za-z0-9._:-]+(/[A-Za-z0-9._~/%?=\&+:#-]*)?$ ]]; }
link_set() { valid_url "$1" || { echo "dashboard: not a plain http or https address, so the robot was not told: $1"; return 1; }
  rssh "printf '%s\n' '$1' > ~/maipai-agent/dashboard-url.new && mv ~/maipai-agent/dashboard-url.new ~/maipai-agent/dashboard-url" && echo "dashboard: the robot now reports $1 to Home" \
    || { echo "dashboard: could not tell the robot. Check its power, Wi-Fi and AGENT_SSH_KEY."; return 1; }; }
link_clear() { rssh "[ ! -f ~/maipai-agent/dashboard-url ] || : > ~/maipai-agent/dashboard-url" && echo "dashboard: the robot now tells Home the dashboard is stopped" || echo "dashboard: could not reach the robot to clear its address; run stop again when it is on."; }
running() { [ -f "$PID" ] && kill -0 "$(cat "$PID")" 2>/dev/null; }
case "${1:-status}" in
  start)
    [ -x "$PY" ] || { echo "dashboard: the host is not deployed. Run: bash scripts/host-deploy.sh host"; exit 1; }
    running && { echo "dashboard: already running at http://$ADDR:$PORT/"; link_set "http://$ADDR:$PORT/" || true; exit 0; }
    [ -n "$ADDR" ] || { echo "dashboard: no private network address found. Set MAIPAI_DASHBOARD_HOST."; exit 1; }
    export MAIPAI_REACHY_FRONT_START="${MAIPAI_REACHY_FRONT_START:-bash $(cd "$(dirname "$0")/.." && pwd)/agent/route-a/serve.sh start}"   # the brain page starts Local Mini on a click when it is not running
    MAIPAI_REACHY_DAEMON_HOST="${MAIPAI_REACHY_DAEMON_HOST:-reachy-mini.local}" nohup caffeinate -i "$PY" -m maipai_body.reachy_dashboard --daemon-host "${MAIPAI_REACHY_DAEMON_HOST:-reachy-mini.local}" --host "$ADDR" --port "$PORT" > "$LOG" 2>&1 &
    echo $! > "$PID"
    bash scripts/timeout.sh 60 bash -c "until curl -s -m3 -o /dev/null http://$ADDR:$PORT/; do sleep 1; done" || { echo "dashboard: did not answer at http://$ADDR:$PORT/ within 60 seconds, so the robot was not given its address. Read $LOG, fix the error it names, then run: bash scripts/dashboard-run.sh start"; exit 1; }
    curl -s -m5 -o /dev/null -w "dashboard: http %{http_code} at http://$ADDR:$PORT/\n" "http://$ADDR:$PORT/"
    link_set "http://$ADDR:$PORT/" || true
    ;;
  stop) running && echo "dashboard: stopped" || echo "dashboard: not running"; pkill -f "maipai_body.reachy_dashboard" 2>/dev/null; rm -f "$PID"; link_clear ;;
  link-set) link_set "${2:-}" ;;      # tell the robot an address (used by start; tests)
  link-clear) link_clear ;;
  status) running && echo "dashboard: running at http://$ADDR:$PORT/ (pid $(cat "$PID"))" || echo "dashboard: not running" ;;
  *) echo "usage: dashboard-run.sh start|stop|status"; exit 2 ;;
esac
