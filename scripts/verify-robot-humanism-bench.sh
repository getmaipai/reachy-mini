#!/usr/bin/env bash
# Intent: HUM-70. Run the staged humanism bench on the awake robot without fetching assets.
# Usage: MAIPAI_ROBOT_BENCH=1 bash scripts/verify.sh robot-humanism-bench (models already staged on robot)
# Placement: robot-specific hardware verify mode. Upstream: none.
set -u
cd "$(dirname "$0")/.." || exit 2
if [ "${MAIPAI_ROBOT_BENCH:-}" != 1 ]; then
  echo "robot-humanism-bench: set MAIPAI_ROBOT_BENCH=1 after staging models through the hub asset route and opening duplex conversation."
  exit 1
fi
KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
HOST="${MAIPAI_ROBOT_HOST:-reachy-mini.local}"
DEST="/home/pollen/scratch/maipai-weights/humanism"
SSH=(ssh -o ConnectTimeout=10 -o BatchMode=yes)
[ -f "$KEY" ] && SSH+=(-i "$KEY" -o IdentitiesOnly=yes)
if ! "${SSH[@]}" "pollen@$HOST" "mkdir -p $DEST"; then
  echo "robot-humanism-bench: cannot reach the robot; check its SSH alias and power."
  exit 1
fi
"${SSH[@]}" "pollen@$HOST" "cat > $DEST/robot_humanism_bench.py" < scripts/bench/robot_humanism_bench.py || exit 1
if ! "${SSH[@]}" "pollen@$HOST" "cd $DEST && /venvs/apps_venv/bin/python robot_humanism_bench.py"; then
  echo "robot-humanism-bench: measurement failed; see the robot output and confirm the awake duplex session."
  exit 1
fi
