#!/bin/bash
# Intent: Pollen's play_move reads the clock twice, so a goto's last step (or a clock step) can ask for a time outside the move and
# fail it with "time value is out of range [0,1]". Clamp it in Pollen's interpolation.py, keep a backup, restart the daemon on change.
set -euo pipefail

TARGET="${AGENT_INTERPOLATION:-/venvs/mini_daemon/lib/python3.12/site-packages/reachy_mini/utils/interpolation.py}"
BACKUP="$TARGET.maipai-orig"
MARK="# maipai-agent move clock"
CHECK='    if t < 0 or t > 1:'
RESTART_URL="${AGENT_DAEMON_RESTART_URL-http://127.0.0.1:8000/api/daemon/restart}"

MODE="${1:-apply}"
case "$MODE" in
  apply|undo) ;;
  *) echo "usage: move-clock.sh apply|undo" >&2; exit 2 ;;
esac

restart_daemon() {
  [ -n "$RESTART_URL" ] || return 0
  curl -sS -m 10 -X POST "$RESTART_URL" >/dev/null || echo "The daemon did not take the restart at $RESTART_URL. Restart reachy-mini-daemon yourself so the change takes effect." >&2
}

if [ ! -f "$TARGET" ]; then
  echo "Pollen's interpolation file is missing: $TARGET. Set AGENT_INTERPOLATION to the installed path, then run move-clock.sh $MODE." >&2
  exit 1
fi

if [ "$MODE" = undo ]; then
  if ! grep -qF "$MARK" "$TARGET"; then echo "No move clock edit in $TARGET; nothing to undo."; exit 0; fi
  if [ ! -f "$BACKUP" ]; then echo "The backup $BACKUP is missing. Reinstall the reachy_mini package to get Pollen's file back." >&2; exit 1; fi
  cp -p "$BACKUP" "$TARGET"
  echo "Restored Pollen's original $TARGET."
  restart_daemon
  exit 0
fi

if grep -qF "$MARK" "$TARGET"; then echo "Move clock edit already in place; nothing changed."; exit 0; fi
if ! grep -qxF "$CHECK" "$TARGET"; then
  echo "Pollen's $TARGET has no time range check where the kit expects it, so it was left alone. Update the kit for this daemon version." >&2
  exit 1
fi
cp -p "$TARGET" "$BACKUP"
awk -v check="$CHECK" -v mark="$MARK" '$0 == check && !seen { seen = 1; print "    t = min(1.0, max(0.0, t))  " mark } { print }' "$BACKUP" > "$TARGET.tmp"
if ! python3 -c 'import sys; compile(open(sys.argv[1]).read(), sys.argv[1], "exec")' "$TARGET.tmp"; then
  rm -f "$TARGET.tmp"
  echo "The edited file does not compile, so $TARGET was left as it was. Report this as a kit bug." >&2
  exit 1
fi
cat "$TARGET.tmp" > "$TARGET"
rm -f "$TARGET.tmp"
echo "Applied the move clock clamp to $TARGET."
restart_daemon
