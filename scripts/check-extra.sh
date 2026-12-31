#!/usr/bin/env bash
# Intent: this robot's own gates, run last by check.sh (bot-owned, never overwritten by sync-bot.sh).
set -eu
cd "$(dirname "$0")/.."
PY=python3; [ -x host/.venv/bin/python ] && PY=host/.venv/bin/python
$PY scripts/dashboard-words-check.py || { echo "dashboard-words: the settings page is over its word budget. Shorten the rows or help lines named above."; exit 1; }
# Behavior guard (commons bot-host >= 0.76.0): commons defines every behavior and Home message type, this robot only implements it.
$PY -m maipai_bot_host.behavior_guard agent --debt docs/design/behavior-debt.txt --seams docs/design/body-seams.txt --capabilities agent/capabilities.txt || { echo "behavior: see the lines above. Fix the offender, or (for a known one that is now fixed) delete its line in docs/design/behavior-debt.txt and lower the count."; exit 1; }

# The kit imports Pollen's conversation app by name, and those names are pinned here: an app update that renames one fails this gate
# before the robot does. Add a name after a proof on the robot. Point AGENT_APP_IMPORT_DIR elsewhere to check another copy.
APP_DIR="${AGENT_APP_IMPORT_DIR-$PWD/agent}"
PINNED_APP_MODULES="moves dance_emotion_moves"
# `from reachy_mini_conversation_app import x` carries no dot for the grep to see, and may span lines, so those names are read from the syntax tree.
from_names="$($PY -c 'import ast, sys
for path in sys.argv[1:]:
    for node in ast.walk(ast.parse(open(path, encoding="utf-8").read(), path)):
        if isinstance(node, ast.ImportFrom) and node.module == "reachy_mini_conversation_app":
            print(*(a.name for a in node.names), sep="\n")' "$APP_DIR"/*.py)"
used="$( { grep -hoE 'reachy_mini_conversation_app\.[A-Za-z_][A-Za-z0-9_]*' "$APP_DIR"/*.py | sed 's/.*conversation_app\.//'; printf '%s\n' "$from_names"; } | grep . | sort -u)"
extra="$(comm -13 <(printf '%s\n' $PINNED_APP_MODULES | sort -u) <(printf '%s\n' "$used" | grep .))"
[ -z "$extra" ] || { echo "conversation-app: $(echo $extra | tr '\n' ' ')is imported from agent but not pinned in scripts/check-extra.sh. Prove it on the robot, add the name to PINNED_APP_MODULES, then run again."; exit 1; }
echo "conversation-app: ok ($(printf '%s\n' "$used" | grep . | wc -l | tr -d ' ') modules pinned)"

# The kit runs Pollen's Python daemon: the governor patches its backend file and restarts its unit. The Rust rewrite is watched, not shipped.
grep -q 'reachy_mini/daemon/backend/robot/backend.py' agent/governor.sh || { echo "python daemon: agent/governor.sh no longer patches Pollen's Python backend file. Point it at the installed backend.py path, then run again."; exit 1; }
grep -q 'systemctl restart reachy-mini-daemon' agent/governor.sh || { echo "python daemon: agent/governor.sh no longer restarts the reachy-mini-daemon unit. Put the restart back, then run again."; exit 1; }
if grep -rqE 'daemon[-_]rs' agent/*.py agent/*.sh; then echo "python daemon: something in agent wires in the Rust daemon. Keep the kit on the Python daemon, or move the Rust note into docs."; exit 1; fi
echo "python daemon: ok"