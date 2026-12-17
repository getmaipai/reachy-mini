#!/usr/bin/env bash
# Intent: prove the whole path for Home's cues on the real robot: this Mac's speaker says the wake word and two lines, the hub decides, and the robot's log and head pose show the cue arriving and the head moving.
# Usage: bash scripts/verify.sh robot-e2e-cues   (needs the robot asleep beside this Mac, paired to a Home hub that sends cues; it speaks out loud for about a minute)
#   E2E_ABOUT / E2E_MAYBE override the two spoken lines. E2E_SAY_DEVICE names the speaker to use. The kit is not stopped: this is a real conversation, and the robot goes back to sleep by itself.
# The hub decides what each line gets (nothing, a glance, a tilt, an answer), so this reports what happened and passes only when at least one cue
# from Home arrived and the head moved with it. Pose rows: .runs/robot-e2e-pose.tsv. Robot log lines: .runs/robot-e2e-log.txt.
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
HOST="${MAIPAI_ROBOT_HOST:-reachy-mini.local}"
SSH=(ssh -o ConnectTimeout=10 -o BatchMode=yes)
[ -f "$KEY" ] && SSH+=(-i "$KEY" -o IdentitiesOnly=yes)
mkdir -p .runs
ABOUT="${E2E_ABOUT:-I think Reechy is a funny little robot. He just sits there all day.}"
MAYBE="${E2E_MAYBE:-Could you tell me what the weather is like today?}"
# Untested since the change (2026-12-15): the owner heard the default voice say the name as three syllables. The name is two, "REE-chee", so it is spelled for the voice.
SAY=(say); [ -n "${E2E_VOICE:-}" ] && SAY=(say -v "$E2E_VOICE")     # a better installed voice, if there is one (list: say -v '?')
[ -n "${E2E_SAY_DEVICE:-}" ] && SAY+=(-a "$E2E_SAY_DEVICE")     # for example "Mac Studio Speakers" when the default output is a silent monitor (list: say -a '?')
command -v say >/dev/null || { echo "FAIL robot-e2e-cues: this needs the macOS say command for the voice. Run it on a Mac beside the robot."; exit 1; }

"${SSH[@]}" "pollen@$HOST" 'grep -q "\"cue\"" ~/maipai-agent/home_client.py && test -f ~/maipai-agent/home_gestures.py' || { echo "FAIL robot-e2e-cues: the robot's kit has no cue code (or the robot cannot be reached). Deploy first: bash scripts/agent-deploy.sh"; exit 1; }
ASLEEP='! pgrep -f "maipai-agent/home_bod[y].py" >/dev/null && curl -s -m3 localhost:8000/api/state/full | grep -q "\"control_mode\":\"disabled\"" && ! grep -a "waking up\|going to sleep\|service start" ~/maipai-agent/agent.log | tail -1 | grep -q "waking up"'
"${SSH[@]}" "pollen@$HOST" "$ASLEEP" || { echo "FAIL robot-e2e-cues: the robot is awake, waking, or another test is using it. Run this while it sleeps."; exit 1; }
START="$("${SSH[@]}" "pollen@$HOST" 'date "+%Y-%m-%d %H:%M:%S"; wc -l < ~/maipai-agent/home.log')"
STAMP="$(echo "$START" | head -1)"; HOMELINES="$(echo "$START" | tail -1)"

# Wake it by voice, up to four tries.
WOKE=0
for _ in 1 2 3 4; do
  "${SAY[@]}" "Hey Reechy"
  sleep 4
  if "${SSH[@]}" "pollen@$HOST" "awk -v s='$STAMP' '\$0 >= s' ~/maipai-agent/agent.log | grep -aq 'waking up'"; then WOKE=1; break; fi
done
[ "$WOKE" = 1 ] || { echo "FAIL robot-e2e-cues: the robot did not wake to \"Hey Reachy\" from this Mac's speaker in four tries. Turn the Mac's volume up or move it closer."; exit 1; }

# Sample the head pose on the robot for 75 seconds while the lines are spoken.
"${SSH[@]}" "pollen@$HOST" 'python3 - > /tmp/maipai-e2e-pose.tsv' <<'PY' &
import json, math, time, urllib.request
t0 = time.time()
while time.time() - t0 < 75:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8000/api/state/full", timeout=1.0) as r:
            d = json.loads(r.read())
        h = d["head_pose"]
        print("\t".join(str(v) for v in [round(time.time(), 2)] + [round(math.degrees(h[k]), 1) for k in ("yaw", "pitch", "roll")] + [round(math.degrees(d["body_yaw"]), 1)]), flush=True)
    except Exception:
        pass
    time.sleep(0.1)
PY
SAMPLER=$!
sleep 30                                   # the wake takes 10 to 17 s, then the robot looks around once
T_ABOUT="$(date +%s)"; "${SAY[@]}" "$ABOUT"
sleep 14
T_MAYBE="$(date +%s)"; "${SAY[@]}" "$MAYBE"
sleep 6
"${SAY[@]}" "$MAYBE"                               # keep talking: an offer is taken by a second line from the same place
sleep 14
wait "$SAMPLER"
"${SSH[@]}" "pollen@$HOST" "cat /tmp/maipai-e2e-pose.tsv; rm -f /tmp/maipai-e2e-pose.tsv" > .runs/robot-e2e-pose.tsv
"${SSH[@]}" "pollen@$HOST" "tail -n +$((HOMELINES + 1)) ~/maipai-agent/home.log | grep -a 'cue:\|turn: head\|turn: skipped\|wake look\|search:'; date +%s" > .runs/robot-e2e-log.txt

python3 -I - "$T_ABOUT" "$T_MAYBE" <<'PY'
import sys
sys.path.insert(0, "scripts/robot")
import result

t_about, t_maybe = float(sys.argv[1]), float(sys.argv[2])
lines = [line.rstrip() for line in open(".runs/robot-e2e-log.txt", errors="replace")]
robot_now = float(lines[-1]) if lines and lines[-1].isdigit() else None
log = lines[:-1] if robot_now else lines
rows = [[float(v) for v in line.split("\t")] for line in open(".runs/robot-e2e-pose.tsv") if line.strip()]
cues = [line for line in log if "cue:" in line]
started = [line.split("cue: ")[1] for line in cues]
measured = [("cues_from_home", len(cues)), ("cue_lines", "|".join(started) or "none"),
            ("voice_turns", sum(1 for line in log if "turn: head" in line))]


def spread(index, start, seconds):
    seen = [row[index] for row in rows if start <= row[0] <= start + seconds]
    return round(max(seen) - min(seen), 1) if seen else 0.0


# The two clocks differ by a few seconds at most; the windows are wide enough for that.
measured += [("yaw_spread_after_about_deg", spread(1, t_about, 14.0)), ("roll_spread_after_about_deg", spread(3, t_about, 14.0)),
             ("yaw_spread_after_maybe_deg", spread(1, t_maybe, 20.0)), ("roll_spread_after_maybe_deg", spread(3, t_maybe, 20.0)), ("pose_rows", len(rows))]
moved = any("started" in line for line in cues) and (max(spread(1, t_about, 14.0), spread(1, t_maybe, 20.0)) >= 8.0 or max(spread(3, t_about, 14.0), spread(3, t_maybe, 20.0)) >= 6.0)
for line in log:
    print("  robot: " + line)
want = ["cues_from_home>=1 with a started cue", "head moved with it (yaw spread>=8 or roll spread>=6)"]
result.record(result.line("PASS" if moved else "FAIL", "robot-e2e-cues", "talk-timing-3", "home", "robot", measured, want), "robot-e2e-cues")
sys.exit(0 if moved else 1)
PY
