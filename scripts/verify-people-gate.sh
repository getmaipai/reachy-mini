#!/usr/bin/env bash
# Intent: prove HP1 (people gate v0): the host replays recorded scenes into a Home test hub, which answers a person with a face in the voice's direction and nobody else. Prints the `people-gate-v0` line.
# Usage: bash scripts/verify.sh people-gate   (MAIPAI_HOME_DIR = a Home checkout that has backend/tests/peopleGateReplay.test.ts; default: the sibling checkout)
# Placement: bot-owned verify mode. Upstream: none. Never touches a robot, audio or the live hub (port 8787); the hub is Home's own test hub with a stub engine.
cd "$(dirname "$0")/.." || exit 2
HOME_DIR="${MAIPAI_HOME_DIR:-$(cd ../../../../home 2>/dev/null && pwd)}"
[ -f "$HOME_DIR/backend/tests/peopleGateReplay.test.ts" ] || { echo "people-gate: no Home checkout with the replay test at '$HOME_DIR'. Set MAIPAI_HOME_DIR to a Home checkout that has landed HP1."; exit 2; }
[ -x host/.venv/bin/python ] || { echo "people-gate: host/.venv is missing. Run 'cd host && uv sync --frozen' first."; exit 2; }
mkdir -p .runs
LOG=.runs/verify-people-gate.log
HOST_DIR="$(pwd)/host"
if (cd "$HOME_DIR/backend" && MAIPAI_REACHY_HOST_DIR="$HOST_DIR" bun test tests/peopleGateReplay.test.ts) > "$LOG" 2>&1; then
  grep -m1 '^people-gate-v0: PASS' "$LOG" || { echo "people-gate: bun passed but printed no PASS line. Log: $LOG"; exit 1; }
else
  echo "people-gate: FAIL. Last lines:"; tail -n 8 "$LOG" | cut -c1-200; exit 1
fi
