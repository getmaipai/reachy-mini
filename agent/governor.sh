#!/bin/bash
# Intent: put the one motion governor (governed_daemon.py) inside Pollen's daemon, where every motor command ends, so no app,
# recorded move, wake or sleep move can exceed the speed limits. run.sh applies it at every boot, so a daemon update gets it back.
# It stays in every brain mode, stock included. If it cannot load, the daemon file is left alone and the kit refuses to move.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
# The daemon venv carries whatever Python it was built with, so the site-packages directory is looked for, not assumed.
SITE="$(printf '%s\n' /venvs/mini_daemon/lib/python3.*/site-packages | sort | tail -n 1)"
TARGET="${AGENT_BACKEND:-$SITE/reachy_mini/daemon/backend/robot/backend.py}"
PYTHON="${AGENT_DAEMON_PYTHON:-/venvs/mini_daemon/bin/python}"
BACKUP="$TARGET.maipai-orig"
MARK="# maipai-agent motion governor"
API="${AGENT_API:-http://127.0.0.1:8000}"; API="${API%/}"      # where the daemon answers, as daemon_link.py says it
RESTART_URL="${AGENT_DAEMON_RESTART_URL-$API/api/daemon/restart}"
# Every route below hangs off the daemon's own address, taken from the restart URL unless it is given on its own.
DAEMON_URL="${AGENT_DAEMON_URL-$(printf '%s' "${RESTART_URL:-$API/api/daemon/restart}" | sed -E 's#^(https?://[^/]+).*#\1#')}"
STATUS_URL="$DAEMON_URL/api/daemon/status"

MODE="${1:-apply}"
case "$MODE" in
  apply|undo) ;;
  *) echo "usage: governor.sh apply|undo" >&2; exit 2 ;;
esac

# The route is read before it is used: a daemon that does not answer on its status route will not take the restart either, and the
# patched file would sit on disk unloaded without anybody saying so.
restart_daemon() {
  [ -n "$RESTART_URL" ] || return 0
  local code
  code="$(curl -s -m 5 -o /dev/null -w '%{http_code}' "$STATUS_URL" 2>/dev/null || true)"
  if [ "$code" != 200 ]; then
    echo "The daemon did not answer on $STATUS_URL (HTTP ${code:-none}), so the change is on disk but not loaded. Start reachy-mini-daemon, then run governor.sh $MODE again." >&2
    return 0
  fi
  curl -sS -f -m 10 -X POST "$RESTART_URL" >/dev/null || echo "The daemon did not take the restart at $RESTART_URL. Restart reachy-mini-daemon yourself so the change takes effect." >&2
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
  # The daemon loads governed_daemon.py and joint_limits.py once, when its process starts, and writes what it loaded (pid and content hashes) to
  # LOADED. A kit update is not in force until the process is started again (its own restart API keeps the old code), so compare content, not
  # file times: a rollback keeps old times and left an old daemon running under newer files. A daemon with no record of its own pid is stale too.
  # Pollen's sudo grant allows exactly this restart.
  LOADED="${AGENT_GOVERNOR_LOADED:-/tmp/maipai-governor-loaded}"
  PID="${AGENT_DAEMON_PID:-$(pgrep -of 'reachy_mini\.daemon\.app\.main' 2>/dev/null || true)}"
  if [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null; then
    stale=""
    if ! grep -qx "pid $PID" "$LOADED" 2>/dev/null; then
      stale="the running daemon has not recorded which governor code it loaded"
    else
      for f in governed_daemon.py joint_limits.py; do
        want="$(sha256sum "$HERE/$f" 2>/dev/null | cut -d' ' -f1 || true)"
        [ -n "$want" ] || want="$(shasum -a 256 "$HERE/$f" | cut -d' ' -f1)"
        grep -qx "$f $want" "$LOADED" 2>/dev/null || stale="$f on disk is not the one the running daemon loaded"
      done
    fi
    if [ -n "$stale" ]; then
      echo "$stale; restarting the daemon so the new limits are in force."
          ${AGENT_DAEMON_PROCESS_RESTART-sudo -n /usr/bin/systemctl restart reachy-mini-daemon} || echo "The daemon was not restarted. Run: sudo systemctl restart reachy-mini-daemon" >&2
    fi
  fi
  exit 0
fi
if ! PYTHONPATH="$HERE" "$PYTHON" -c 'import governed_daemon, maipai_bot_host.motion_governor'; then
  echo "The daemon's Python cannot load the motion governor, so $TARGET was left alone. Run install.sh again." >&2
  exit 1
fi
# A power cut in the middle of a write can leave a truncated backend on disk: the start of Pollen's file, or one that does not parse.
# Only then is it restored from $BACKUP. Any other unmarked file is Pollen's current one (a daemon update), and becomes the new backup.
size_of() { wc -c < "$1" | tr -d ' '; }
if [ -f "$BACKUP" ] && { { [ "$(size_of "$TARGET")" -lt "$(size_of "$BACKUP")" ] && head -c "$(size_of "$TARGET")" "$BACKUP" | cmp -s - "$TARGET"; } \
     || ! "$PYTHON" -c 'import ast, sys; ast.parse(open(sys.argv[1]).read())' "$TARGET" >/dev/null 2>&1; }; then
  echo "The installed $TARGET is cut short or does not parse: restoring Pollen's file from $BACKUP before patching."
  cp -p "$BACKUP" "$TARGET"
else
  cp -p "$TARGET" "$BACKUP"
fi
TMP="$TARGET.tmp"
cp -p "$TARGET" "$TMP"                  # keeps the target's own mode; the next line replaces the content
cat "$BACKUP" > "$TMP"
printf '\n\n%s\nimport sys as _maipai_sys\n_maipai_sys.path.append("%s")\nimport governed_daemon as _maipai_governed  # noqa: E402\n_maipai_governed.apply(RobotBackend)\n' "$MARK" "$HERE" >> "$TMP"
sync                                     # the data is on the disk before the name moves over it
mv "$TMP" "$TARGET"
echo "Applied the motion governor to $TARGET."
restart_daemon
