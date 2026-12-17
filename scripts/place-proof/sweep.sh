#!/usr/bin/env bash
# Record one sweep on the robot and bring the pictures to this computer. Proof of concept (place memory phase 0).
# Usage: AGENT_SSH_KEY=~/.ssh/key bash sweep.sh NAME DEST_DIR
# It pauses the kit (holding the kit's own lock so cron cannot restart it mid-sweep), records, restarts the kit,
# copies the pictures here and deletes them from the robot.
set -euo pipefail
NAME="${1:?Give a sweep name, like kitchen-day1}"
DEST="${2:?Give a folder on this computer for the recordings}"
HERE="$(cd "$(dirname "$0")" && pwd)"
SSH=(ssh -i "${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}" -o IdentitiesOnly=yes -o ConnectTimeout=8 pollen@reachy-mini.local)
SCP=(scp -q -i "${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}" -o IdentitiesOnly=yes)
"${SSH[@]}" 'rm -rf /tmp/place-proof && mkdir -p /tmp/place-proof/out'
"${SCP[@]}" "$HERE/record.py" "$HERE/robot_sweep.py" pollen@reachy-mini.local:/tmp/place-proof/
"${SSH[@]}" 'bash -s' "$NAME" <<'REMOTE' || { echo "No pictures were saved. Read the lines above and run this again." >&2; exit 1; }
set -u
NAME="$1"
# cron starts run.sh on every fifth minute and it waits 30 s for the kit's lock. Stopping the kit inside that window
# hands the lock to cron, so wait until the window has passed and 90 s remain before the next one.
while :; do s=$(( $(date +%s) % 300 )); [ "$s" -gt 40 ] && [ "$s" -lt 210 ] && break; sleep 5; done
for p in $(pgrep -f "^/home/pollen/maipai-agent/.venv/bin/python /home/pollen/maipai-agent/agent_service.py"); do kill "$p"; done
sleep 3
for p in $(pgrep -f "/home/pollen/maipai-agent/(home_client|home_body|wake_listener)\.py"); do kill "$p"; done
sleep 2
cd /tmp/place-proof
flock -w 40 /tmp/maipai-agent.lock /venvs/apps_venv/bin/python robot_sweep.py "$NAME" /tmp/place-proof/out; rc=$?
[ $rc -eq 0 ] || echo "The sweep did not run (exit $rc): the kit's lock was taken or the robot refused. The kit is being restarted; run this again."
nohup setsid bash /home/pollen/maipai-agent/run.sh >/tmp/run.out 2>&1 </dev/null &
sleep 4
ps -eo args | grep -c "[k]it_service.py" | sed 's/^/kit processes after restart: /'
exit $rc
REMOTE
mkdir -p "$DEST"
"${SCP[@]}" -r "pollen@reachy-mini.local:/tmp/place-proof/out/$NAME" "$DEST/"
"${SSH[@]}" 'rm -rf /tmp/place-proof'
echo "saved $(ls "$DEST/$NAME" | grep -c jpg) pictures to $DEST/$NAME; removed from the robot"
