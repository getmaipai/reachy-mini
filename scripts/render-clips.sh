#!/usr/bin/env bash
# Intent: render the robot's canned clip pack once, on this computer, with the Local Mini voice (KittenTTS); nothing is synthesized on the robot.
# Usage: bash scripts/render-clips.sh   (needs `bash spark/route-a/serve.sh start` run once so the front's venv and voice model exist; writes spark/clips/*.wav and stamps spark/clips/manifest.json)
# Placement: bot-owned script; ids, pools and rendering reuse commons bot-host (speech/clip_render.py). Upstream: none.
cd "$(dirname "$0")/.." || exit 2
BASE="${MAIPAI_REACHY_HOST_DIR:-$HOME/.local/share/maipai-reachy-host}/route-a"
VENV_PY="$BASE/venv/bin/python"
HOST_PY=host/.venv/bin/python
[ -x "$VENV_PY" ] || { echo "render-clips: the front's venv is missing. Run: bash spark/route-a/serve.sh start, then run this again."; exit 1; }
[ -x "$HOST_PY" ] || { echo "render-clips: host/.venv is missing. Run: cd host && uv sync, then run this again."; exit 1; }
WORK="$(mktemp -d)"; trap 'rm -rf "${WORK:?}"' EXIT
"$VENV_PY" -I scripts/robot/kitten_synth.py spark/clips/manifest.json "$WORK" || exit 1
"$HOST_PY" -I scripts/robot/render_clips.py spark/clips/manifest.json "$WORK" spark/clips || exit 1
