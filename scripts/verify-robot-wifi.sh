#!/usr/bin/env bash
# Intent: prove Wi-Fi power save is off on the robot's saved profiles and the link to the gateway is clean for 60 s.
# Usage: bash scripts/verify.sh robot-wifi   (about 70 s; read-only on the robot; needs agent/system/40-wifi-powersave.sh applied)
# Thresholds (assumption, written down): loss 0 of 60, p95 <= 50 ms, max <= 150 ms. Lessons: L-02-37 (3 and 10 percent loss with power save on),
# the hotspot fallback measured about 110 ms (WF), NW1 (Wi-Fi stalls). The live setting is read back from NetworkManager, not assumed.
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
HOST="${1:-reachy-mini.local}"
KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
SSH=(ssh -o ConnectTimeout=8 -o BatchMode=yes)
[ -f "$KEY" ] && SSH+=(-i "$KEY" -o IdentitiesOnly=yes)
RAW="$("${SSH[@]}" "pollen@$HOST" 'gw=$(ip route | awk "/default/{print \$3; exit}"); echo "GW $gw"; for n in $(nmcli -t -f NAME,TYPE connection show | awk -F: "\$2==\"802-11-wireless\"{gsub(/ /,\"_\"); print \$1}"); do echo "PROFILE $n $(nmcli -g 802-11-wireless.powersave connection show "${n//_/ }")"; done; ls /etc/NetworkManager/conf.d/zz-maipai-wifi-powersave.conf 2>&1 | sed "s/^/DROPIN /"; ping -c 60 -i 1 "$gw" 2>&1' 2>&1)"
python3 -I - "$RAW" <<'PY'
import re
import sys
sys.path.insert(0, "scripts/robot")
import result
raw = sys.argv[1]
profiles = re.findall(r"^PROFILE (\S+) (.*)$", raw, re.M)
off = [n for n, v in profiles if v.strip() in ("disable", "2", "2 (disable)")]
times = sorted(float(x) for x in re.findall(r"time=([0-9.]+) ms", raw))
sent = re.search(r"(\d+) packets transmitted, (\d+) received", raw)
lost = int(sent.group(1)) - int(sent.group(2)) if sent else 60
p95 = times[int(len(times) * 0.95) - 1] if times else 9999
worst = times[-1] if times else 9999
ok = bool(profiles) and len(off) == len(profiles) and "DROPIN /etc" in raw and lost == 0 and p95 <= 50 and worst <= 150
text = result.line("PASS" if ok else "FAIL", "robot-wifi", "B", "none", "agent",
                   [("powersave_off", "%d/%d" % (len(off), len(profiles))), ("loss", "%d/60" % lost), ("p95_ms", p95), ("max_ms", worst)],
                   ["powersave_off=all", "loss=0/60", "p95_ms<=50", "max_ms<=150"])
result.record(text, "robot-wifi")
sys.exit(0 if ok else 1)
PY
