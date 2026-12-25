#!/bin/bash
# Intent: put the one motion governor (governed_daemon.py) inside Pollen's daemon, where every motor command ends, so no app,
# recorded move, wake or sleep move can exceed the speed limits. run.sh applies it at every boot, so a daemon update gets it back.
# It stays in every brain mode, stock included. If it cannot load, the daemon file is left alone and the kit refuses to move.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
SITE=/venvs/mini_daemon/lib/python3.12/site-packages
TARGET="${AGENT_BACKEND:-$SITE/reachy_mini/daemon/backend/robot/backend.py}"
PYTHON="${AGENT_DAEMON_PYTHON:-/venvs/mini_daemon/bin/python}"
BACKUP="$TARGET.maipai-orig"
MARK="# maipai-agent motion governor"
RESTART_URL="${AGENT_DAEMON_RESTART_URL-http://127.0.0.1:8000/api/daemon/restart}"

MODE="${1:-apply}"
case "$MODE" in
  apply|undo) ;;
  *) echo "usage: governor.sh apply|undo" >&2; exit 2 ;;
esac

restart_daemon() {
  [ -n "$RESTART_URL" ] || return 0
  curl -sS -m 10 -X POST "$RESTART_URL" >/dev/null || echo "The daemon did not take the restart at $RESTART_URL. Restart reachy-mini-daemon yourself so the change takes effect." >&2
}

if [ ! -f "$TARGET" ]; then
  echo "Pollen's motor backend is missing: $TARGET. Set AGENT_BACKEND to the installed path, then run governor.sh $MODE." >&2
  exit 1
fi

if [ "$MODE" = undo ]; then
  if ! grep -qF "$MARK" "$TARGET"; then echo "No motion governor in $TARGET; nothing to undo."; exit 0; fi
  if [ ! -f "$BACKUP" ]; then echo "The backup $BACKUP is missing. Reinstall the reachy_mini package to get Pollen's file back." >&2; exit 1; fi
  cp -p "$BACKUP" "$TARGET"
  echo "Restored Pollen's original $TARGET. Motion is no longer limited."
  restart_daemon
  exit 0
fi

if grep -qF "$MARK" "$TARGET"; then
  # The daemon loads governed_daemon.py once, when its process starts. A newer file (a kit update) is not in force until the
  # process is started again; its own restart API keeps the old code. Pollen's sudo grant allows exactly this restart.
  PID="$(pgrep -of 'reachy_mini\.daemon\.app\.main' 2>/dev/null || true)"
  if [ -n "$PID" ] && [ -d "/proc/$PID" ] && { [ "$HERE/governed_daemon.py" -nt "/proc/$PID" ] || [ "$HERE/joint_limits.py" -nt "/proc/$PID" ]; }; then
    echo "governed_daemon.py is newer than the running daemon; restarting the daemon so the new limits are in force."
    ${AGENT_DAEMON_PROCESS_RESTART-sudo -n /usr/bin/systemctl restart reachy-mini-daemon} || echo "The daemon was not restarted. Run: sudo systemctl restart reachy-mini-daemon" >&2
  fi
  exit 0
fi
if ! PYTHONPATH="$HERE" "$PYTHON" -c 'import governed_daemon, maipai_bot_host.motion_governor'; then
  echo "The daemon's Python cannot load the motion governor, so $TARGET was left alone. Run install.sh again." >&2
  exit 1
fi
cp -p "$TARGET" "$BACKUP"
{
  cat "$BACKUP"
  printf '\n\n%s\nimport sys as _maipai_sys\n_maipai_sys.path.append("%s")\nimport governed_daemon as _maipai_governed  # noqa: E402\n_maipai_governed.apply(RobotBackend)\n' "$MARK" "$HERE"
} > "$TARGET.tmp"
cat "$TARGET.tmp" > "$TARGET"
rm -f "$TARGET.tmp"
echo "Applied the motion governor to $TARGET."
restart_daemon
