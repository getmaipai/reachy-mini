#!/usr/bin/env bash
# Intent: prove the robot's link watchdog fires its recovery action when the gateway is unreachable, then stands down when it answers again.
# Usage: bash scripts/verify.sh robot-link   (about 90 s; needs the kit deployed; Wi-Fi is not touched: a throwaway firewall table drops pings to the gateway for 45 s)
# The watchdog runs here in dry-run mode with short timers (fail 15 s, interval 3 s), so `nmcli device reconnect` is logged, not run. The real commands'
# syntax is checked with `nmcli` help only. Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
HOST="${1:-reachy-mini.local}"
KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
SSH=(ssh -o ConnectTimeout=8 -o BatchMode=yes)
[ -f "$KEY" ] && SSH+=(-i "$KEY" -o IdentitiesOnly=yes)
LOG="$("${SSH[@]}" "pollen@$HOST" 'bash -s' < scripts/robot/link-proof.sh 2>&1)"
DEV="$("${SSH[@]}" "pollen@$HOST" 'nmcli device reconnect --help 2>&1 | head -1; sudo -n nft list tables | grep -c maipai_linktest' 2>&1 | tr '\n' ' ')"
python3 -I - "$LOG" "$DEV" <<'PY'
import re
import sys
sys.path.insert(0, "scripts/robot")
import result
log, dev = sys.argv[1], sys.argv[2]
down = len(re.findall(r"DOWN", log))
actions = len(re.findall(r"link action: reconnect", log))
recovered = len(re.findall(r"recovered after .* standing down", log))
after = log.split("standing down")[-1] if recovered else ""
extra = len(re.findall(r"link action:", after))
cleaned = dev.rstrip().endswith("0")
ok = down >= 3 and actions == 1 and recovered == 1 and extra == 0 and cleaned
text = result.line("PASS" if ok else "FAIL", "robot-link", "C", "none", "agent",
                   [("down_checks", down), ("recovery_action", actions), ("stood_down", recovered), ("actions_after_recovery", extra), ("test_table_removed", int(cleaned))],
                   ["down_checks>=3", "recovery_action=1", "stood_down=1", "actions_after_recovery=0"])
result.record(text + ("" if ok else " first_fail=" + log[-120:].replace("\n", "|").replace(" ", "_")), "robot-link")
sys.exit(0 if ok else 1)
PY
