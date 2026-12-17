#!/usr/bin/env bash
# Intent: prove the robot keeps its system journal across reboots, capped, and that the kit logs stay small.
# Usage: bash scripts/verify.sh robot-journal            config proof: the drop-in, the journal directory, the size cap, the kit log sizes (30 s, no reboot)
#        ROBOT_JOURNAL_REBOOT=1 bash scripts/verify.sh robot-journal   adds the reboot proof: a marker written before a software reboot is read after it
#                                                      (about 3 minutes; REBOOTS the robot; run it only when someone can power-cycle the robot if it does not return)
# Without ROBOT_JOURNAL_REBOOT the result line says reboot_proof=pending.
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
HOST="${1:-reachy-mini.local}"
KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
SSH=(ssh -o ConnectTimeout=5 -o BatchMode=yes)
[ -f "$KEY" ] && SSH+=(-i "$KEY" -o IdentitiesOnly=yes)
r() { "${SSH[@]}" "pollen@$HOST" "$1"; }
CAP=$((6 * 1024 * 1024))
r true >/dev/null 2>&1 || { echo "FAIL robot-journal: the robot is not reachable. Check it with scripts/verify.sh robot."; exit 1; }
CONF="$(r 'systemd-analyze cat-config systemd/journald.conf 2>/dev/null | grep -E "^(Storage|SystemMaxUse)=" | tr "\n" " "')"
JS="$(r 'sudo -n /usr/local/sbin/maipai-system journal-status 2>/dev/null')"; DIR="$(echo "$JS" | sed -n 's/.*dirs=\([0-9]*\).*/\1/p')"
USED="$(echo "$JS" | sed -n 's/.*mb=\([0-9]*\).*/\1/p')"
KITLOG="$(r 'stat -c %s ~/maipai-agent/agent.log')"
WAKELOG="$(r 'stat -c %s ~/maipai-agent/wake.log')"
CONFIG=bad; case "$CONF" in *"Storage=persistent"*"SystemMaxUse=200M"*) CONFIG=ok ;; esac
REBOOT=pending; BOOTS=""; FOUND=""
if [ "${ROBOT_JOURNAL_REBOOT:-}" = 1 ]; then
  MARK="maipai-journal-proof-$(date +%s)"
  r "logger -t maipai-proof $MARK; sudo -n /usr/local/sbin/maipai-system journal apply" >/dev/null 2>&1
  r 'sudo -n /usr/local/sbin/maipai-system reboot' >/dev/null 2>&1
  /bin/sleep 25
  UP=0
  for _ in $(seq 40); do if r true >/dev/null 2>&1; then UP=1; break; fi; /bin/sleep 4; done
  if [ "$UP" = 1 ]; then
    BOOTS="$(r 'journalctl --list-boots --no-pager | wc -l')"
    FOUND="$(r "journalctl -b -1 --no-pager 2>/dev/null | grep -c $MARK")"
    REBOOT=fail; [ "${BOOTS:-0}" -ge 2 ] && [ "${FOUND:-0}" -ge 1 ] && REBOOT=ok
  else
    REBOOT=no_return
  fi
fi
VERDICT=PASS
[ "$CONFIG" = ok ] && [ "${DIR:-0}" -ge 1 ] && [ "${USED:-999}" -le 200 ] && [ "${KITLOG:-$CAP}" -le "$CAP" ] && [ "${WAKELOG:-$CAP}" -le "$CAP" ] || VERDICT=FAIL
case "$REBOOT" in fail|no_return) VERDICT=FAIL ;; esac
python3 -I - "$VERDICT" "$CONFIG" "$DIR" "$USED" "$KITLOG" "$WAKELOG" "$REBOOT" <<'PY'
import sys
sys.path.insert(0, "scripts/robot")
import result
v, config, d, used, kitlog, wakelog, reboot = sys.argv[1:8]
result.record(result.line(v, "robot-journal", 8, "none", "agent",
    [("config", config), ("journal_dirs", d), ("used_mb", used), ("kit_log_bytes", kitlog), ("wake_log_bytes", wakelog), ("reboot_proof", reboot)],
    ["config=ok", "journal_dirs>=1", "used_mb<=200", "kit_log_bytes<=6291456", "reboot_proof=ok|pending"]), "robot-journal")
PY
[ "$VERDICT" = PASS ]
