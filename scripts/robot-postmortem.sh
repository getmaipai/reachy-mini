#!/usr/bin/env bash
# Intent: read-only checks to run first when the robot comes back after dropping off the network. It changes nothing on the robot.
# Usage: bash scripts/robot-postmortem.sh [robot-host-or-ip]      (key: AGENT_SSH_KEY, else ~/.ssh/id_reachy_mini)
# Prints sections: reachability, uptime and reboots, the last boot's end, power and thermal clues, network state, our firewall table and
# whether it matches the confirmation file, our kit's last changes. Output goes to the screen and .runs/postmortem-<time>.txt.
# Placement: bot-owned diagnostic. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
HOST="${1:-reachy-mini.local}"
KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
SSH=(ssh -o ConnectTimeout=8 -o BatchMode=yes)
[ -f "$KEY" ] && SSH+=(-i "$KEY" -o IdentitiesOnly=yes)
mkdir -p .runs
OUT=".runs/postmortem-$(date -u +%Y%m%dT%H%MZ).txt"
{
echo "== reachability from this computer"
ping -c2 -t3 "$HOST" 2>&1 | tail -2
"${SSH[@]}" "pollen@$HOST" 'echo ssh: ok' 2>&1 | tail -1
echo "== remote reads (no changes)"
"${SSH[@]}" "pollen@$HOST" 'bash -s' 2>&1 <<'REMOTE'
section() { echo; echo "-- $1"; }
section "uptime and clock"; uptime; date -u; uptime -s
section "reboots (last)"; last -x reboot shutdown 2>/dev/null | head -8
section "boots in the journal (persistent only after slice 8)"; journalctl --list-boots --no-pager 2>&1 | tail -4
section "end of the previous boot (needs a persistent journal)"; journalctl -b -1 -n 40 --no-pager 2>&1 | tail -40
section "kernel clues: power, undervoltage, thermal, wifi"; journalctl -k -b 0 --no-pager 2>/dev/null | grep -i -E "under-?voltage|throttl|thermal|brcmfmac|wlan0|mmc|oom|panic" | tail -15
section "vcgencmd throttled (0x0 is clean)"; vcgencmd get_throttled 2>&1; vcgencmd measure_temp 2>&1
section "battery and power service (if present)"; systemctl list-units --no-pager 2>/dev/null | grep -i -E "power|battery" | head -5; journalctl -u '*power*' -b -1 -n 15 --no-pager 2>/dev/null | tail -15
section "addresses and routes"; ip -br addr; ip route
section "NetworkManager"; nmcli -t -f DEVICE,STATE,CONNECTION device 2>&1; nmcli -t -f NAME,TYPE,AUTOCONNECT connection show 2>&1 | head -10; journalctl -u NetworkManager -b 0 -n 20 --no-pager 2>/dev/null | tail -20
section "wifi signal"; iw dev wlan0 link 2>&1 | head -6
section "our firewall table (tcp 22, 7860, 8000 only)"; sudo -n /usr/local/sbin/maipai-system nft-list 2>&1 | head -50
section "firewall confirmation file and cron"; ls -l ~/maipai-agent/.ports-confirmed 2>&1; crontab -l 2>&1 | grep -E "maipai|nft"
section "kit deploy stamp and last kit log lines"; cat ~/maipai-agent/DEPLOYED 2>&1; tail -15 ~/maipai-agent/agent.log 2>&1
section "daemon"; curl -s -m5 localhost:8000/api/daemon/status 2>&1 | head -c 400; echo
REMOTE
} 2>&1 | tee "$OUT"
echo "postmortem: saved to $OUT"
