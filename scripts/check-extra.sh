#!/usr/bin/env bash
# Intent: this robot's own gates, run last by check.sh (bot-owned, never overwritten by sync-bot.sh).
set -eu
cd "$(dirname "$0")/.."
PY=python3; [ -x host/.venv/bin/python ] && PY=host/.venv/bin/python
$PY scripts/dashboard-words-check.py || { echo "dashboard-words: the settings page is over its word budget. Shorten the rows or help lines named above."; exit 1; }
# Behavior guard (commons bot-host >= 0.76.0): commons defines every behavior and Home message type, this robot only implements it.
$PY -m maipai_bot_host.behavior_guard agent --debt docs/design/behavior-debt.txt --seams docs/design/body-seams.txt --capabilities docs/design/agent-capabilities.txt || { echo "behavior: see the lines above. Fix the offender, or (for a known one that is now fixed) delete its line in docs/design/behavior-debt.txt and lower the count."; exit 1; }
