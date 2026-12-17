#!/usr/bin/env bash
# Intent: prove the robot's ports 8000 and 22 answer only the listed computers, and SSH still works after the rules.
# Usage: bash scripts/verify.sh robot-ports   (about 1 minute; needs the robot with agent/system/20-ports.sh applied)
# It drops this computer from the web-port list for 30 s (the rules put it back by themselves), then confirms the rules for good.
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
HOST="${1:-reachy-mini.local}"
KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
SSH=(ssh -o ConnectTimeout=10 -o BatchMode=yes)
[ -f "$KEY" ] && SSH+=(-i "$KEY" -o IdentitiesOnly=yes)
r() { "${SSH[@]}" "pollen@$HOST" "$1"; }
code() { curl -s -o /dev/null -m 5 -w '%{http_code}' "http://$HOST:8000/api/daemon/status" 2>/dev/null; }
ALLOWED="$(code)"
SSH_OK=0; r true && SSH_OK=1
# a timed drop: load the same rules with the web-port sets empty (through the root helper); the real rules reload in 30 s
r 'cd ~/maipai-agent && sed -E "/set api[46]/ s/elements = \{[^}]*\}//" maipai-input.rules > ports-test.rules && sudo -n /usr/local/sbin/maipai-system nft-load ~/maipai-agent/ports-test.rules && (setsid nohup bash -c "sleep 30; sudo -n /usr/local/sbin/maipai-system nft-load ~/maipai-agent/maipai-input.rules; rm -f ~/maipai-agent/ports-test.rules" >/dev/null 2>&1 </dev/null &)' || { echo "FAIL robot-ports: the port rules are not loaded on the robot. Deploy with scripts/agent-deploy.sh first."; exit 1; }
DENIED="$(code)"
SSH_DURING=0; r true && SSH_DURING=1
bash scripts/timeout.sh 40 bash -c 'until curl -s -o /dev/null -m 3 "http://'"$HOST"':8000/api/daemon/status"; do :; done'
BACK="$(code)"
CONFIRMED=0
if [ "$SSH_OK" = 1 ] && [ "$SSH_DURING" = 1 ] && r 'touch ~/maipai-agent/.ports-confirmed'; then CONFIRMED=1; fi
VERDICT=PASS
[ "$ALLOWED" = 200 ] && [ "$DENIED" = 000 ] && [ "$BACK" = 200 ] && [ "$SSH_OK" = 1 ] && [ "$SSH_DURING" = 1 ] && [ "$CONFIRMED" = 1 ] || VERDICT=FAIL
python3 -I - "$VERDICT" "$ALLOWED" "$DENIED" "$BACK" "$SSH_OK$SSH_DURING" "$CONFIRMED" <<'PY'
import sys
sys.path.insert(0, "scripts/robot")
import result
v, allowed, denied, back, ssh, conf = sys.argv[1:7]
result.record(result.line(v, "robot-ports", 4, "none", "agent", [
    ("allowed", allowed), ("denied", "timeout" if denied == "000" else denied), ("back", back),
    ("ssh_ok", 1 if ssh == "11" else 0), ("confirmed", conf)], ["allowed=200", "denied=timeout", "ssh_ok=1"]), "robot-ports")
PY
[ "$VERDICT" = PASS ]
