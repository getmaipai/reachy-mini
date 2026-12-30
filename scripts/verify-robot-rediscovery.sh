#!/usr/bin/env bash
# Intent: prove brain rediscovery on a robot. This online proof is never part of offline verification.
# Usage: AGENT_SSH_KEY=... MAIPAI_ROBOT_IP=... MAIPAI_BRAIN_IP=... bash scripts/verify-robot-rediscovery.sh
set -u
cd "$(dirname "$0")/.." || exit 2
HOST="${MAIPAI_ROBOT_IP:?Set MAIPAI_ROBOT_IP to the robot address}"
KEY="${AGENT_SSH_KEY:?Set AGENT_SSH_KEY to the SSH key path}"
BRAIN_IP="${MAIPAI_BRAIN_IP:?Set MAIPAI_BRAIN_IP to the LAN address of this computer}"
BRAIN_IP2="${MAIPAI_BRAIN_IP2:-$BRAIN_IP}"
SSH=(ssh -i "$KEY" -o IdentitiesOnly=yes -o HostKeyAlias=reachy-mini.local -o BatchMode=yes -o ConnectTimeout=10 "pollen@$HOST")
HOST_PYTHON="${MAIPAI_HOST_PYTHON:-$HOME/.local/share/maipai-reachy-host/current/venv/bin/python}"
if ! PYTHONPATH=host "$HOST_PYTHON" -c "import maipai_body.link.discovery" >/dev/null 2>&1; then
  echo "refusing: $HOST_PYTHON cannot import maipai_body.link.discovery; install the maipai-reachy-host venv (pip install -e host) or point MAIPAI_HOST_PYTHON at a python with it" >&2
  exit 3
fi
ANNOUNCER_PID=""
stop_announcer() { if [ -n "$ANNOUNCER_PID" ]; then kill "$ANNOUNCER_PID" 2>/dev/null || true; wait "$ANNOUNCER_PID" 2>/dev/null || true; ANNOUNCER_PID=""; fi; }
trap stop_announcer EXIT INT TERM
start_announcer() { PYTHONPATH=host "$HOST_PYTHON" -m maipai_body.link.discovery --serve --ip "$1" >/dev/null 2>&1 & ANNOUNCER_PID=$!; }
log_count() { "${SSH[@]}" 'wc -l < ~/maipai-agent/agent.log' | tr -d ' '; }
wait_log() {
  local pattern="$1" limit="$2" start="$3" count=0
  while [ "$count" -lt "$limit" ]; do
    if "${SSH[@]}" "tail -n +$((start + 1)) ~/maipai-agent/agent.log | grep -Eq '$pattern'"; then return 0; fi
    sleep 2
    count=$((count + 2))
  done
  return 1
}
START="$(log_count)"
ok=1
start_announcer "$BRAIN_IP"
wait_log 'brain (heard|found)' 30 "$START" || true   # a warm-up: the robot may already hold this address
stop_announcer
LOST_START="$(log_count)"
wait_log 'brain lost' 60 "$LOST_START" || ok=0
FOUND_START="$(log_count)"
T0=$(date +%s)
start_announcer "$BRAIN_IP2"
wait_log 'brain found' 60 "$FOUND_START" || ok=0
FOUND_S=$(( $(date +%s) - T0 ))
stop_announcer
LOST_CLIP=1; BACK_CLIP=1
"${SSH[@]}" "tail -n +$((START + 1)) ~/maipai-agent/agent.log | grep -F 'clip brain.lost' >/dev/null" || { ok=0; LOST_CLIP=0; }
"${SSH[@]}" "tail -n +$((START + 1)) ~/maipai-agent/agent.log | grep -F 'clip brain.back' >/dev/null" || { ok=0; BACK_CLIP=0; }
python3 -I - "$ok" "$FOUND_S" "$LOST_CLIP" "$BACK_CLIP" <<'PY'
import sys
sys.path.insert(0, "scripts/robot")
import result
ok, found_s, lost_clip, back_clip = (int(a) for a in sys.argv[1:5])
verdict = "PASS" if ok else "FAIL"
measured = [("lost_clip", lost_clip), ("found_s", found_s), ("back_clip", back_clip)]
text = result.line(verdict, "robot-rediscovery", 25, "none", "agent", measured,
                   ["lost_clip=1", "found_s<=60", "back_clip=1"])
result.record(text, "robot-rediscovery")
PY
[ "$ok" -eq 1 ]
