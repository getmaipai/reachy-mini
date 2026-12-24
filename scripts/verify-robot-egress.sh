#!/usr/bin/env bash
# Intent: prove Stock has telemetry off and no PostHog peers, then prove closed egress blocks WAN while preserving LAN and restores Stock.
# Usage: bash scripts/verify.sh robot-egress   (needs robot; closed rules self-lift after 180 s unless .egress-confirmed exists)
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
SECS="${EGRESS_SECS:-180}"
KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
SSH=(ssh -o ConnectTimeout=10 -o BatchMode=yes)
[ -f "$KEY" ] && SSH+=(-i "$KEY" -o IdentitiesOnly=yes)
python3 -I - "$SECS" <<'PY'
import json
import sys
import time
import urllib.request
import socket
import subprocess
sys.path.insert(0, "scripts/robot")
import result
robot = __import__("os").environ.get("MAIPAI_ROBOT_HOST", "reachy-mini.local")
def robot_ip():       # Python's own lookup of a .local name fails now and then on macOS; ask a few times and use the number
    for _ in range(5):
        try:
            return __import__("socket").gethostbyname(robot)
        except OSError:
            time.sleep(1)
    return robot
base = f"http://{robot_ip()}:8000"

secs = sys.argv[1]
watch = ""
v = "FAIL"
ssh = ["ssh", "-o", "ConnectTimeout=10", "-o", "BatchMode=yes"]
key = __import__("os").environ.get("AGENT_SSH_KEY", __import__("os").path.expanduser("~/.ssh/id_reachy_mini"))
if __import__("os").path.isfile(key): ssh += ["-i", key, "-o", "IdentitiesOnly=yes"]
target = "pollen@" + robot
def remote(command):
    return subprocess.run(ssh + [target, command], capture_output=True, text=True, timeout=20)
tel = remote("curl -s -m5 localhost:8000/api/telemetry")
telemetry = str(json.loads(tel.stdout)["enabled"]).lower() if tel.returncode == 0 else "unknown"
names = ("us.i.posthog.com", "eu.i.posthog.com", "app.posthog.com", "us-assets.i.posthog.com")
robot_posthog = set()
for name in names:
    got = remote("getent ahostsv4 " + name + " | awk '{print $1}' | sort -u")
    robot_posthog.update(got.stdout.split())
mac_posthog = {ip for name in names for ip in __import__("socket").gethostbyname_ex(name)[2]}
closed, stock = False, False
try:
    deploy = subprocess.run(["bash", "scripts/agent-deploy.sh", robot], env={**__import__("os").environ, "AGENT_EGRESS_MODE":"closed","AGENT_SKIP_TESTS":"1","AGENT_EGRESS_LIFT_S":"420"}, capture_output=True, text=True, timeout=300)
    if deploy.returncode:
        watch = "closed_deploy_failed"
    else:
        time.sleep(25)
        https1 = remote("curl -k -s -m5 https://1.1.1.1 >/dev/null; echo $?")
        https2 = remote("curl -s -m5 https://huggingface.co >/dev/null; echo $?")
        dns = remote("getent hosts reachy-mini.local >/dev/null; echo $?")
        api = urllib.request.urlopen(base + "/api/state/full", timeout=5).status == 200
        macssh = subprocess.run(ssh + [target, "true"], capture_output=True, timeout=15).returncode == 0
        until = time.monotonic() + 30
        closed = https1.stdout.strip().endswith("0") is False and https2.stdout.strip().endswith("0") is False and dns.stdout.strip().endswith("0") and api and macssh
        lan_ok = dns.stdout.strip().endswith("0") and api and macssh
        probe = " probe[https1=%s https2=%s dns=%s api=%d ssh=%d]" % (https1.stdout.strip()[-3:], https2.stdout.strip()[-3:], dns.stdout.strip()[-3:], int(api), int(macssh))
        while time.monotonic() < until:
            # a dropped attempt waits in SYN-SENT for good: judge closed by connections that were made (see egress_watch.py)
            # A connection opened before the rules loaded stays ESTAB for minutes while its packets are dropped, so closed means no
            # outside socket's acknowledged bytes grew over the sample (egress_watch.py EGRESS_ACKED), not that none is listed.
            w = subprocess.run([sys.executable, "-I", "scripts/robot/egress_watch.py", "5", target], capture_output=True, text=True,
                               env={**__import__("os").environ, "EGRESS_ACKED": "1"})
            if "non_lan=0" in w.stdout:
                closed = closed and True; break
            time.sleep(2)
        else: closed = False
finally:
    restore = subprocess.run(["bash", "scripts/agent-deploy.sh", robot], env={**__import__("os").environ, "AGENT_EGRESS_MODE":"stock","AGENT_SKIP_TESTS":"1"}, capture_output=True, text=True, timeout=300)
    if restore.returncode == 0:
        restored = remote("curl -s -m8 https://huggingface.co >/dev/null; echo $?")     # Stock reaches Pollen's hosted names again
        stock = restored.returncode == 0 and restored.stdout.split()[:1] == ["0"]
    else:
        watch += " restore_failed:self_lift_180s"
sample = subprocess.run([sys.executable, "-I", "scripts/robot/egress_watch.py", "1", target], capture_output=True, text=True)
details = sample.stdout.strip()
peers = details.split("peers=",1)[1] if "peers=" in details else "-"
allips = set(peers.split(",")) - {"-"}
posthog = allips & (robot_posthog | mac_posthog)
owner = remote("ss -tnp state established | tail -n +2")
stock_peers = len(allips)
watch = "telemetry=%s posthog_peers=%d closed_blocks=%d lan_ok=%d restored=%d stock_peers=%d owners=%s" % (telemetry, len(posthog), int(closed), int(lan_ok if 'lan_ok' in locals() else False), int(stock), stock_peers, "_".join(owner.stdout.split())[:100])
watch += globals().get("probe", "")
v = "PASS" if telemetry == "false" and not posthog and closed and stock else "FAIL"
text = result.line(v, "robot-egress", 4, "none", "agent",
                   [(k, val) for k, val in (item.split("=",1) for item in watch.split() if "=" in item)],
                   ["telemetry=false", "posthog_peers=0", "closed_blocks=1", "lan_ok=1", "restored=1", "stock_peers=N"])
first_fail = "" if v == "PASS" else watch.replace(" ", "_")
result.record(text + ("" if not first_fail else " first_fail=" + first_fail), "robot-egress")
print(text + ("" if not first_fail else " first_fail=" + first_fail))
sys.exit(0 if v == "PASS" else 1)
PY
