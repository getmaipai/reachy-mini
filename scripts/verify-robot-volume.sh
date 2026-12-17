#!/usr/bin/env bash
# Intent: prove the speaker volume stays at the agent.env setting through a wake and five SSH logins.
# Usage: bash scripts/verify.sh robot-volume   (about 4 minutes; wakes the robot once and puts it back to sleep; needs the robot)
# Method: sleep the robot, wake it, sample the volume each second for 135 s from one SSH session, log in five more times during
# the hold, then check the value at 130 s, the longest stretch off the setting after it was first reached, and any login that found it changed.
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
HOST="${1:-reachy-mini.local}"
KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
SSH=(ssh -o ConnectTimeout=10 -o BatchMode=yes)
[ -f "$KEY" ] && SSH+=(-i "$KEY" -o IdentitiesOnly=yes)
r() { "${SSH[@]}" "pollen@$HOST" "$1"; }
WORK="$(mktemp -d)"; trap 'rm -rf "${WORK:?}"' EXIT
SETTING="$(r '. ~/maipai-agent/agent.env 2>/dev/null; echo ${AGENT_VOLUME:-85}')"
asleep() { r 'curl -s -m5 localhost:8000/api/state/full' | python3 -c 'import json,sys; h=json.load(sys.stdin)["head_pose"]; print("1" if h["pitch"]>0.3 and h["z"]<-0.03 else "0")'; }
[ "$(asleep)" = 1 ] || { r 'curl -s -m10 -X POST localhost:8000/api/move/play/goto_sleep >/dev/null'; for _ in $(seq 30); do [ "$(asleep)" = 1 ] && break; /bin/sleep 2; done; }
[ "$(asleep)" = 1 ] || { echo "FAIL robot-volume: the robot did not go to sleep first. Check it with scripts/verify.sh robot."; exit 1; }
r 'curl -s -m5 -X POST -H "Content-Type: application/json" -d "{\"volume\": 62}" localhost:8000/api/volume/set >/dev/null'   # start from Pollen's own level
# one sampling session for the whole run
"${SSH[@]}" "pollen@$HOST" 'for i in $(seq 135); do echo "$i $(curl -s -m2 localhost:8000/api/volume/current | python3 -c "import json,sys; print(json.load(sys.stdin)[\"volume\"])" 2>/dev/null)"; sleep 1; done' > "$WORK/samples" 2>/dev/null &
SAMPLER=$!
r 'curl -s -m10 -X POST localhost:8000/api/move/play/wake_up >/dev/null'
LOGIN_CHANGES=0
for at in 30 50 70 90 110; do
  /bin/sleep 18
  seen="$(r 'curl -s -m3 localhost:8000/api/volume/current' | python3 -c 'import json,sys; print(json.load(sys.stdin)["volume"])' 2>/dev/null)"
  [ "$seen" = "$SETTING" ] || LOGIN_CHANGES=$((LOGIN_CHANGES + 1))
done
wait "$SAMPLER"
r 'curl -s -m10 -X POST localhost:8000/api/move/play/goto_sleep >/dev/null'
python3 -I - "$WORK/samples" "$SETTING" "$LOGIN_CHANGES" <<'PY'
import sys
sys.path.insert(0, "scripts/robot")
import result
path, setting, logins = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
samples = {}
for line in open(path):
    parts = line.split()
    if len(parts) == 2 and parts[1].isdigit():
        samples[int(parts[0])] = int(parts[1])
first_ok = next((t for t in sorted(samples) if samples[t] == setting), None)
longest = run = 0
if first_ok is not None:
    for t in sorted(samples):
        if t < first_ok:
            continue
        run = run + 1 if samples[t] != setting else 0
        longest = max(longest, run)
at130 = samples.get(130)
ok = at130 == setting and first_ok is not None and longest <= 6 and logins == 0
text = result.line("PASS" if ok else "FAIL", "robot-volume", 5, "stock", "spark",
                   [("at_130s", "setting" if at130 == setting else at130), ("max_off_s", longest), ("login_changes", logins), ("first_ok_s", first_ok), ("samples", len(samples))],
                   ["at_130s=setting", "max_off_s<=6", "login_changes=0"])
result.record(text, "robot-volume")
sys.exit(0 if ok else 1)
PY
