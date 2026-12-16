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
running() { [ -f "$PID" ] && kill -0 "$(cat "$PID")" 2>/dev/null; }
case "${1:-status}" in
  start)
    [ -x "$PY" ] || { echo "dashboard: the host is not deployed. Run: bash scripts/host-deploy.sh host"; exit 1; }
    running && { echo "dashboard: already running at http://$ADDR:$PORT/"; exit 0; }
    [ -n "$ADDR" ] || { echo "dashboard: no private network address found. Set MAIPAI_DASHBOARD_HOST."; exit 1; }
    export MAIPAI_REACHY_FRONT_START="${MAIPAI_REACHY_FRONT_START:-bash $(cd "$(dirname "$0")/.." && pwd)/spark/route-a/serve.sh start}"   # the brain page starts Local Mini on a click when it is not running
    MAIPAI_REACHY_DAEMON_HOST="${MAIPAI_REACHY_DAEMON_HOST:-reachy-mini.local}" nohup caffeinate -i "$PY" -m maipai_body.reachy_dashboard --daemon-host "${MAIPAI_REACHY_DAEMON_HOST:-reachy-mini.local}" --host "$ADDR" --port "$PORT" > "$LOG" 2>&1 &
    echo $! > "$PID"
    bash scripts/timeout.sh 60 bash -c "until curl -s -m3 -o /dev/null http://$ADDR:$PORT/; do :; done"
    curl -s -m5 -o /dev/null -w "dashboard: http %{http_code} at http://$ADDR:$PORT/\n" "http://$ADDR:$PORT/"
    ;;
  stop) running && echo "dashboard: stopped" || echo "dashboard: not running"; pkill -f "maipai_body.reachy_dashboard" 2>/dev/null; rm -f "$PID" ;;
  status) running && echo "dashboard: running at http://$ADDR:$PORT/ (pid $(cat "$PID"))" || echo "dashboard: not running" ;;
  *) echo "usage: dashboard-run.sh start|stop|status"; exit 2 ;;
esac
