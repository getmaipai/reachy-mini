#!/usr/bin/env bash
# Intent: prove the deployed host, run on this computer, reads the robot's daemon by name and takes no robot lock.
# Usage: bash scripts/verify.sh host-reach   (needs host-deploy.sh host first, and the robot; MAIPAI_REACHY_DAEMON_HOST names the robot)
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
BASE="${MAIPAI_HOST_HOME:-$HOME/.local/share/maipai-reachy-host}"
BIN="$BASE/current/venv/bin/reachy-mini"
[ -x "$BIN" ] || { echo "FAIL host-reach: the host is not deployed. Run: bash scripts/host-deploy.sh host"; exit 1; }
KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
SSH=(ssh -o ConnectTimeout=10 -o BatchMode=yes)
[ -f "$KEY" ] && SSH+=(-i "$KEY" -o IdentitiesOnly=yes)
OUT="$("$BIN" status 2>&1)"
LINE="$(echo "$OUT" | grep '^Robot:' | head -1)"
VERSION="$(echo "$LINE" | sed -n 's/.*daemon \([0-9][0-9.]*\).*/\1/p')"
MS="$(echo "$LINE" | sed -n 's/.*state read \([0-9]*\) ms.*/\1/p')"
# the robot lock: after the command ends, nothing from this computer may still hold a connection to the daemon port
MYADDR="$("${SSH[@]}" pollen@"${MAIPAI_REACHY_DAEMON_HOST:-reachy-mini.local}" 'echo $SSH_CONNECTION' 2>/dev/null | cut -d' ' -f1)"
HELD="$("${SSH[@]}" pollen@"${MAIPAI_REACHY_DAEMON_HOST:-reachy-mini.local}" "ss -tn state established '( sport = :8000 )' | grep -c '$MYADDR'" 2>/dev/null)"
LOCK=taken; [ "${HELD:-1}" = 0 ] && LOCK=not_taken
VERDICT=PASS
[ "$VERSION" = 1.16.0 ] && [ "${MS:-999}" -le 200 ] && [ "$LOCK" = not_taken ] || VERDICT=FAIL
python3 -I - "$VERDICT" "${VERSION:-none}" "${MS:-none}" "$LOCK" "$LINE" <<'PY'
import sys
sys.path.insert(0, "scripts/robot")
import result
v, ver, ms, lock, line = sys.argv[1:6]
text = result.line(v, "host-reach", 3, "none", "host", [("daemon", ver), ("state_read_ms", ms), ("robot_lock", lock)],
                   ["daemon=1.16.0", "state_read_ms<=200", "robot_lock=not_taken"])
result.record(text + ("" if v == "PASS" else " first_fail=" + line.replace(" ", "_")[:80]), "host-reach")
PY
[ "$VERDICT" = PASS ]
