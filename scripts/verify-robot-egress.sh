#!/usr/bin/env bash
# Intent: prove the egress mode the robot is set to: stock reaches Pollen with telemetry off and no PostHog peers; closed blocks WAN and keeps LAN.
# Usage: bash scripts/verify.sh robot-egress   (needs robot; reads the robot's mode and changes nothing)
#   EGRESS_EXPECT=stock|closed  judge against this mode instead of the robot's own
#   EGRESS_PROVE=1              deploy closed, prove it, then put the robot's own mode back (unconfirmed rules self-lift)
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
mac_posthog = set()
for name in names:
    try:
        mac_posthog.update(socket.gethostbyname_ex(name)[2])
    except OSError:
        pass                          # the robot's own answers above still count
env = __import__("os").environ
def deploy_mode(value, **more):       # redeploy the kit with one egress mode
    return subprocess.run(["bash", "scripts/agent-deploy.sh", robot], env={**env, "AGENT_EGRESS_MODE": value, "AGENT_SKIP_TESTS": "1", **more},
                          capture_output=True, text=True, timeout=300)
def hosted():                         # does the robot reach one of Pollen's hosted names
    got = remote("curl -s -m8 https://huggingface.co >/dev/null; echo $?")
    return got.returncode == 0 and got.stdout.split()[:1] == ["0"]
def fail(reason):
    text = result.line("FAIL", "robot-egress", 4, "none", "agent", [("first_fail", reason)], ["mode_read=1"])
    result.record(text, "robot-egress")
    sys.exit(1)
read = remote("grep -s '^AGENT_EGRESS_MODE=' ~/maipai-agent/agent.env | tail -n1; true")
if read.returncode:
    fail("mode_unreadable:check_power,_Wi-Fi_and_AGENT_SSH_KEY")
configured = "closed" if read.stdout.strip().split("=", 1)[-1].strip("\"'") == "closed" else "stock"
prove = env.get("EGRESS_PROVE") == "1"
expect = "closed" if prove else env.get("EGRESS_EXPECT") or configured
if expect not in ("stock", "closed"):
    fail("EGRESS_EXPECT_must_be_stock_or_closed")
closed, lan_ok, restored = False, False, True
probe = ""
def prove_closed():
    global closed, lan_ok, probe, watch
    https1 = remote("curl -k -s -m5 https://1.1.1.1 >/dev/null; echo $?")
    https2 = remote("curl -s -m5 https://huggingface.co >/dev/null; echo $?")
    dns = remote("getent hosts reachy-mini.local >/dev/null; echo $?")
    try:
        api = urllib.request.urlopen(base + "/api/state/full", timeout=5).status == 200
    except OSError:
        api = False
    macssh = subprocess.run(ssh + [target, "true"], capture_output=True, timeout=15).returncode == 0
    until = time.monotonic() + 30
    closed = https1.stdout.strip().endswith("0") is False and https2.stdout.strip().endswith("0") is False and dns.stdout.strip().endswith("0") and api and macssh
    lan_ok = dns.stdout.strip().endswith("0") and api and macssh
    probe = " probe[https1=%s https2=%s dns=%s api=%d ssh=%d]" % (https1.stdout.strip()[-3:], https2.stdout.strip()[-3:], dns.stdout.strip()[-3:], int(api), int(macssh))
    while closed and time.monotonic() < until:
        # a dropped attempt waits in SYN-SENT for good: judge closed by connections that were made (see egress_watch.py)
        # A connection opened before the rules loaded stays ESTAB for minutes while its packets are dropped, so closed means no
        # outside socket's acknowledged bytes grew over the sample (egress_watch.py EGRESS_ACKED), not that none is listed.
        w = subprocess.run([sys.executable, "-I", "scripts/robot/egress_watch.py", "5", target], capture_output=True, text=True,
                           env={**env, "EGRESS_ACKED": "1"})
        if "non_lan=0" in w.stdout:
            break
        time.sleep(2)
    else:
        closed = False
if prove:
    try:
        if deploy_mode("closed", AGENT_EGRESS_LIFT_S="420").returncode:
            watch = "closed_deploy_failed"
        else:
            time.sleep(int(env.get("EGRESS_SETTLE_S", "25")))
            prove_closed()
    finally:
        if deploy_mode(configured).returncode:
            restored = False
            watch += " restore_failed:self_lift_180s"
        elif configured == "stock":
            restored = hosted()        # Stock reaches Pollen's hosted names again
elif expect == "closed":
    prove_closed()
else:
    restored = hosted()
sample = subprocess.run([sys.executable, "-I", "scripts/robot/egress_watch.py", "1", target], capture_output=True, text=True)
details = sample.stdout.strip()
peers = details.split("peers=",1)[1] if "peers=" in details else "-"
allips = set(peers.split(",")) - {"-"}
posthog = allips & (robot_posthog | mac_posthog)
owner = remote("ss -tnp state established | tail -n +2")
stock_peers = len(allips)
watch += " expect=%s telemetry=%s posthog_peers=%d closed_blocks=%d lan_ok=%d restored=%d stock_peers=%d owners=%s" % (
    expect, telemetry, len(posthog), int(closed), int(lan_ok), int(restored), stock_peers, "_".join(owner.stdout.split())[:100])
watch += probe
ok = telemetry == "false" and not posthog and restored and (expect == "stock" or (closed and lan_ok))
v = "PASS" if ok else "FAIL"
want = ["telemetry=false", "posthog_peers=0", "restored=1"] + (["closed_blocks=1", "lan_ok=1"] if expect == "closed" else []) + ["stock_peers=N"]
text = result.line(v, "robot-egress", 4, "none", "agent",
                   [(k, val) for k, val in (item.split("=",1) for item in watch.split() if "=" in item)],
                   want)
first_fail = "" if v == "PASS" else watch.replace(" ", "_")
result.record(text + ("" if not first_fail else " first_fail=" + first_fail), "robot-egress")
print(text + ("" if not first_fail else " first_fail=" + first_fail))
sys.exit(0 if v == "PASS" else 1)
PY
