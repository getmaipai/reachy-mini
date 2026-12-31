#!/usr/bin/env bash
# Intent: PERCEPT-42. Judge the saved attention story; with MAIPAI_ROBOT_STORY=1 record it first (needs the robot awake, a television, a person).
# Usage: [MAIPAI_ROBOT_STORY=1] bash scripts/verify.sh robot-attention-story
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
RESULT=docs/design/results/robot-attention-story.json
if [ "${MAIPAI_ROBOT_STORY:-}" = 1 ]; then
  HOST="${MAIPAI_ROBOT_HOST:-reachy-mini.local}"
  . scripts/lib/ssh.sh; robot_ssh 10
  D='~/scratch/percept-attention'
  "${SSH[@]}" "pollen@$HOST" "mkdir -p $D && cat > $D/story.py" < scripts/bench/robot_attention_story.py || exit 1
  mkdir -p docs/design/results
  # The story's prompts print on this screen as they happen; only the result goes to the file.
  "${SSH[@]}" "pollen@$HOST" "python3 $D/story.py" > "$RESULT.new" && mv "$RESULT.new" "$RESULT" || { rm -f "$RESULT.new"; echo "robot-attention-story: the recording failed. Check the robot is reachable and awake."; exit 1; }
fi
python3 scripts/bench/robot_attention_story.py --check "$RESULT"
