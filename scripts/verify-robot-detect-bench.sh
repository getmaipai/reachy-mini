#!/usr/bin/env bash
# Intent: PERCEPT-03. Judge the saved robot headroom measurement; with MAIPAI_ROBOT_BENCH=1 take it first (needs the owner's word to use the robot).
# Usage: [MAIPAI_ROBOT_BENCH=1] bash scripts/verify.sh robot-detect-bench   (robot awake with the chat app running)
# The script and the model go to ~/scratch/maipai-weights/percept-detect on the robot and run with `uv run --with onnxruntime`, or with Pollen's apps venv (it already has onnxruntime) when the robot has no uv; nothing is installed in the kit.
# Placement: bot-owned verify mode. Upstream: none.
cd "$(dirname "$0")/.." || exit 2
RESULT=docs/design/results/robot-detect-bench.json
if [ "${MAIPAI_ROBOT_BENCH:-}" = 1 ]; then
  KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
  HOST="${MAIPAI_ROBOT_HOST:-reachy-mini.local}"
  SSH=(ssh -o ConnectTimeout=10 -o BatchMode=yes)
  [ -f "$KEY" ] && SSH+=(-i "$KEY" -o IdentitiesOnly=yes)
  D='~/scratch/maipai-weights/percept-detect'
  "${SSH[@]}" "pollen@$HOST" "mkdir -p $D && cat > $D/robot_detect_bench.py" < scripts/bench/robot_detect_bench.py || exit 1
  mkdir -p docs/design/results
  "${SSH[@]}" "pollen@$HOST" "cd $D && { test -f yolox_nano.onnx || curl -fsSL -o yolox_nano.onnx https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_nano.onnx; } && if command -v uv >/dev/null; then uv run --with onnxruntime --with numpy taskset -c 3 python robot_detect_bench.py yolox_nano.onnx; else taskset -c 3 /venvs/apps_venv/bin/python robot_detect_bench.py yolox_nano.onnx; fi" > "$RESULT.new" && mv "$RESULT.new" "$RESULT" || { rm -f "$RESULT.new"; echo "robot-detect-bench: the measurement failed. Check the robot is reachable and awake."; exit 1; }
fi
python3 scripts/bench/robot_detect_bench.py --check "$RESULT"
