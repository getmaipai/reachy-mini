#!/usr/bin/env bash
# Intent: this robot's own gates, run last by check.sh (bot-owned, never overwritten by sync-bot.sh).
set -eu
cd "$(dirname "$0")/.."
PY=python3; [ -x host/.venv/bin/python ] && PY=host/.venv/bin/python
$PY scripts/dashboard-words-check.py || { echo "dashboard-words: the settings page is over its word budget. Shorten the rows or help lines named above."; exit 1; }
