#!/usr/bin/env bash
# Intent: prove Pollen's own wake tone is back (the file matches the package record), the robot boots asleep and silent, and a wake lifts the head within 3 seconds.
# Usage: bash scripts/verify.sh robot-wake-tone [--reboot]   (without --reboot the boot part reads the setting only and the verdict is PARTIAL; --reboot power-cycles the robot, tell the owner first; the wake plays Pollen's 0.4 s tone once)
# Method: hash both wake_up.wav copies against the package RECORD, read AGENT_BOOT_TO_CHAT, sleep then wake the robot through the daemon and time the head lift; with --reboot, reboot and check the head stays down for 90 s.
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
HOST="reachy-mini.local"
KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
SSH=(ssh -o ConnectTimeout=10 -o BatchMode=yes -i "$KEY" -o IdentitiesOnly=yes)
r() { "${SSH[@]}" "pollen@$HOST" "$1"; }
REBOOT=0; [ "${1:-}" = "--reboot" ] && REBOOT=1
QUIET="$HOME/.local/state/reachy-quiet-until"
if [ -f "$QUIET" ] && [ "$(cat "$QUIET")" -gt "$(date +%s)" ] 2>/dev/null; then
  echo "robot-wake-tone: BLOCKED, the owner's quiet window is on. Run this after it ends."; exit 3
fi
HASH="$(r 'python3 - <<E
import base64, hashlib, glob
want = None
for rec in glob.glob("/venvs/mini_daemon/lib/python3.12/site-packages/reachy_mini-*.dist-info/RECORD"):
    for line in open(rec):
        if line.startswith("reachy_mini/assets/wake_up.wav,sha256="):
            want = line.split("sha256=")[1].split(",")[0]
ok = 1
for p in ("/venvs/mini_daemon", "/venvs/apps_venv"):
    got = base64.urlsafe_b64encode(hashlib.sha256(open(p + "/lib/python3.12/site-packages/reachy_mini/assets/wake_up.wav", "rb").read()).digest()).rstrip(b"=").decode()
    ok = ok and got == want
print(int(bool(ok and want)))
E')"
BOOTSET="$(r '. ~/maipai-agent/agent.env 2>/dev/null; echo ${AGENT_BOOT_TO_CHAT:-0}')"
pose() { r 'curl -s -m5 localhost:8000/api/state/full' | python3 -c 'import json,sys; h=json.load(sys.stdin)["head_pose"]; print("1" if h["pitch"]>0.3 and h["z"]<-0.03 else "0")'; }
stamp() { python3 -c 'import datetime; print(datetime.datetime.now().astimezone().isoformat(timespec="milliseconds"))'; }
gosleep() {
  [ "$(pose)" = 1 ] && return
  r 'curl -s -m10 -X POST localhost:8000/api/move/play/goto_sleep >/dev/null'
  for _ in $(seq 30); do [ "$(pose)" = 1 ] && break; /bin/sleep 2; done
}
gosleep
BOOT_AWAKE=0
if [ "$REBOOT" = 1 ]; then
  r 'sudo reboot' >/dev/null 2>&1
  /bin/sleep 60
  for _ in $(seq 40); do r true >/dev/null 2>&1 && break; /bin/sleep 5; done
  /bin/sleep 90
  [ "$(pose)" = 1 ] || BOOT_AWAKE=1
else
  [ "$BOOTSET" = 0 ] || BOOT_AWAKE=1
fi
gosleep
UP=""
for _try in 1 2 3; do   # the kit's own auto-sleep can cut one attempt short; try again
  echo "wake attempt $_try start $(stamp)"
  DETAIL=$(r 'python3 - <<'"'"'PY'"'"'
import json, time, urllib.request
api = "http://127.0.0.1:8000"
def post(path):
    req = urllib.request.Request(api + path, b"{}", {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as response:
        response.read()
def pose():
    with urllib.request.urlopen(api + "/api/state/full", timeout=2) as response:
        head = json.load(response)["head_pose"]
    return not (head["pitch"] > 0.3 and head["z"] < -0.03)
t0 = time.monotonic()
post("/api/motors/set_mode/enabled")
t1 = time.monotonic()
print(f"motor_enable_s={t1-t0:.3f}", flush=True)
wake_start = time.monotonic()
post("/api/move/play/wake_up")
t2 = time.monotonic()
print(f"wake_request_s={t2-wake_start:.3f}", flush=True)
while time.monotonic() - wake_start < 40:
    try:
        if pose():
            print(f"head_up_s={time.monotonic()-wake_start:.1f}", flush=True)
            break
    except Exception:
        pass
    time.sleep(0.1)
else:
    print("head_up_s=99", flush=True)
PY')
  echo "$DETAIL"
  UP=$(printf '%s\n' "$DETAIL" | sed -n 's/^head_up_s=//p' | tail -n 1)
  [ -n "$UP" ] && break
  gosleep
done
r 'curl -s -m10 -X POST localhost:8000/api/move/play/goto_sleep >/dev/null'
python3 -I - "$HASH" "$BOOT_AWAKE" "${UP:-99}" "$REBOOT" <<'PY'
import sys
sys.path.insert(0, "scripts/robot")
import result
h, boot, up, reboot = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4])
ok = h == 1 and boot == 0 and up <= 3
verdict = "PASS" if ok and reboot else ("PARTIAL" if ok else "FAIL")
text = result.line(verdict, "robot-wake-tone", 11, "stock", "robot", [("asset_hash", "record" if h else "differs"), ("boot_awake", boot), ("head_up_s", up), ("boot_checked", "reboot" if reboot else "setting_only")], ["asset_hash=record", "boot_awake=0", "head_up_s<=3"])
result.record(text, "robot-wake-tone")
sys.exit(0 if ok else 1)
PY
