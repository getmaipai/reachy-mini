#!/bin/bash
# Runs ON THE ROBOT for scripts/verify-robot-link.sh: blocks pings to the gateway for 45 s in a throwaway nft table, runs the link watchdog
# in dry-run mode with short timers beside it, then prints its log. Wi-Fi itself is never touched; SSH keeps working. Run by scripts/verify-robot-link.sh over SSH.
KIT="$HOME/maipai-agent"
GW="$(ip route | awk '/default/{print $3; exit}')"
LOG="$(mktemp)"
cleanup() { sudo -n nft delete table inet maipai_linktest 2>/dev/null; }
trap cleanup EXIT
( /bin/sleep 120; sudo -n nft delete table inet maipai_linktest 2>/dev/null ) >/dev/null 2>&1 &   # backstop if this script dies
sudo -n nft add table inet maipai_linktest
sudo -n nft "add chain inet maipai_linktest out { type filter hook output priority 0; policy accept; }"
sudo -n nft "add rule inet maipai_linktest out ip daddr $GW icmp type echo-request drop"
( /bin/sleep 45; cleanup ) &
AGENT_LINK_DRY=1 AGENT_LINK_FAIL_S=15 AGENT_LINK_INTERVAL_S=3 AGENT_LINK_COOLDOWN_S=30 timeout 80 "$KIT/.venv/bin/python" -c "
import sys, time
sys.path.insert(0, '$KIT')
import link_watchdog
link_watchdog.start(lambda m: print(time.strftime('%H:%M:%S'), m, flush=True))
time.sleep(75)
" > "$LOG" 2>&1
cat "$LOG"
rm -f "$LOG"
