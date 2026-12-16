#!/usr/bin/env bash
# Intent: ONE command that proves a change. Prints one result line; the exit code is the verdict (0 pass, 1 fail). Full output goes to .runs/verify-<mode>.log, never to the screen.
# Usage: bash scripts/verify.sh <host|docs|MODE>
#   host  lint (scripts/lint-check.py), type check (scripts/typecheck.py), the tests the change can affect (scripts/test-changed.py), then scripts/check.sh
#   docs  the documentation checks: hygiene on changed files, reading grade, generated indexes
#   MODE  any other mode runs scripts/verify-MODE.sh when the bot has one (bot-owned, for example a hardware or screen check)
# Name the mode you passed in the commit message or the result file (`Test: bash scripts/verify.sh host`). The full test suite still runs before landing.
# Placement: repo gate. Upstream: none.
set -u
MODE="${1:-}"
cd "$(dirname "$0")/.."
case "$MODE" in
  host|docs) ;;
  "") echo "verify: pass one mode: host or docs. Example: bash scripts/verify.sh host"; exit 2 ;;
  *) [ -f "scripts/verify-$MODE.sh" ] || { echo "verify: unknown mode '$MODE'. Use host or docs, or add scripts/verify-$MODE.sh for a bot-specific mode."; exit 2; } ;;
esac
mkdir -p .runs
LOG=".runs/verify-$MODE.log"; : > "$LOG"
PY=python3; [ -x host/.venv/bin/python ] && PY=host/.venv/bin/python
SUMMARY=""; BEGAN=$SECONDS
step() {  # step NAME COMMAND...  : runs it with output to the log; stops the run on failure
  local name="$1"; shift; local t=$SECONDS
  echo "=== $name: $*" >> "$LOG"
  if "$@" >> "$LOG" 2>&1; then
    SUMMARY="$SUMMARY $name $((SECONDS - t))s,"
  else
    echo "verify $MODE: FAIL at $name ($((SECONDS - BEGAN))s). Last lines:"; tail -n 12 "$LOG" | cut -c1-240
    echo "verify $MODE: FAIL at $name. Full log: $LOG"
    exit 1
  fi
}
case "$MODE" in
  host)
    step lint $PY scripts/lint-check.py
    step typecheck $PY scripts/typecheck.py
    step tests python3 scripts/test-changed.py
    step check bash scripts/check.sh
    ;;
  docs)
    CHANGED=$( { git diff --name-only origin/main...HEAD; git diff --name-only HEAD; git ls-files -o --exclude-standard; } | sort -u | while read -r f; do [ -f "$f" ] && echo "$f"; done)
    step hygiene bash scripts/hygiene-check.sh $CHANGED   # changed files only (scripts/check.sh checks the whole tree)
    step grade python3 scripts/docs-grade.py --max 7
    step indexes python3 scripts/repo-map.py --check
    step script-index python3 scripts/make-script-index.py --check
    ;;
  *)
    step "$MODE" bash "scripts/verify-$MODE.sh"
    ;;
esac
echo "verify $MODE: PASS in $((SECONDS - BEGAN))s (${SUMMARY%,})"
exit 0
