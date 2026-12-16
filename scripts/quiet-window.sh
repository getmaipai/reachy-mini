#!/usr/bin/env bash
# Intent: keep the robot silent between two clock times today, then put the volume back. Changes only the speaker volume, through the daemon's own API.
# Usage: bash scripts/quiet-window.sh START END [RESTORE]        for example: bash scripts/quiet-window.sh 13:58 15:00 100
# START and END are local 24-hour times (HH:MM). Every 15 seconds in the window it sets volume 0 (the kit and the app can reset it on a wake). At END, or if this script
# is stopped, it restores RESTORE (default 100). A marker file at ~/.local/state/reachy-quiet-until holds START and END as epoch seconds so other sessions can
# check it before any proof that makes noise (no audio proofs from 5 minutes before START until END).
# Placement: Reachy-only body tooling. Upstream: none.
START="${1:?start time HH:MM}"; END="${2:?end time HH:MM}"; RESTORE="${3:-100}"
HOST="${MAIPAI_REACHY_DAEMON_HOST:-reachy-mini.local}"
API="http://$HOST:8000/api/volume/set"
epoch() { date -j -f "%Y-%m-%d %H:%M:%S" "$(date +%F) $1:00" +%s; }
S="$(epoch "$START")"; E="$(epoch "$END")"
MARK="$HOME/.local/state/reachy-quiet-until"
mkdir -p "$(dirname "$MARK")"
set_vol() { curl -s -m5 -X POST "$API" -H 'content-type: application/json' -d "{\"volume\": $1}" >/dev/null; }
restore() { set_vol "$RESTORE"; rm -f "$MARK"; echo "quiet-window: restored volume $RESTORE at $(date +%H:%M:%S)"; }
trap restore EXIT
echo "$S $E" > "$MARK"
echo "quiet-window: waiting for $START, silent until $END, then volume $RESTORE"
while [ "$(date +%s)" -lt "$S" ]; do /bin/sleep 10; done
echo "quiet-window: silent from $(date +%H:%M:%S)"
while [ "$(date +%s)" -lt "$E" ]; do set_vol 0; /bin/sleep 15; done
