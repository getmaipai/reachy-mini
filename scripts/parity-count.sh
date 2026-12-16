#!/usr/bin/env bash
# Intent: count the parity scoreboard per option and check it (interim until commons C1; removed in slice 41).
# Usage: bash scripts/parity-count.sh --check | --write
#   --check  prints one PASS/FAIL line; fails on an unknown status, a duplicate id, a total other than 138, or a stale counts block
#   --write  rewrites the counts block in the scoreboard
# Placement: repo tooling. Upstream: commons spec/parity (C1, not yet available).
cd "$(dirname "$0")/.." || exit 2
exec python3 -I scripts/robot/parity_count.py "${1:---check}" docs/design/reachy-experience/parity-scoreboard.md
