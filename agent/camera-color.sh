#!/bin/bash
# Intent: put the camera focus, exposure and white balance into Pollen's media server so pictures stop being blurry and red clothing stops looking magenta, restart the daemon when the file changed, and undo puts Pollen's own file back.
set -euo pipefail

TARGET="${AGENT_MEDIA_SERVER:-/venvs/mini_daemon/lib/python3.12/site-packages/reachy_mini/media/media_server.py}"
BACKUP="$TARGET.maipai-orig"
MARK="# maipai-agent camera color"
ANCHOR='camerasrc = Gst.ElementFactory.make("libcamerasrc")'
RESTART_URL="${AGENT_DAEMON_RESTART_URL-http://127.0.0.1:8000/api/daemon/restart}"

MODE="${1:-apply}"
case "$MODE" in
  apply|undo) ;;
  *) echo "usage: camera-color.sh apply|undo" >&2; exit 2 ;;
esac

awb_setting() {
  local value=''
  [ -n "${AGENT_CAMERA_AWB:-}" ] && value="$AGENT_CAMERA_AWB"
  if [ -z "$value" ]; then
    value="$(. "$HOME/maipai-agent/agent.env" 2>/dev/null; printf '%s' "${AGENT_CAMERA_AWB:-}")" || true
  fi
  case "$(printf '%s' "$value" | tr '[:upper:]' '[:lower:]')" in
    auto) printf 'auto\n' ;;
    *) printf 'daylight\n' ;;
  esac
}

read_file() { cat "$1"; }

insert_block() {   # insert_block <file> <indent> writes the block after the anchor line
  awk -v indent="$2" -v mark="$MARK" -v with_awb="$3" '
    { print }
    index($0, "camerasrc = Gst.ElementFactory.make(\"libcamerasrc\")") && !seen {
      seen = 1
      print indent mark
      print indent "try:"
      print indent "    camerasrc.set_property(\"af-mode\", 2)"
      print indent "except Exception:"
      print indent "    pass"
      print indent "try:"
      print indent "    camerasrc.set_property(\"ae-exposure-mode\", 1)"
      print indent "except Exception:"
      print indent "    pass"
      if (with_awb == "yes") {
        print indent "try:"
        print indent "    camerasrc.set_property(\"awb-mode\", 5)"
        print indent "except Exception:"
        print indent "    pass"
      }
    }
  ' "$1" > "$1.tmp" && mv "$1.tmp" "$1"
}

remove_block() {   # remove_block <file> deletes the marker line and its try/except groups, keeping everything else
  awk -v mark="$MARK" '
    !inblock && index($0, mark) { inblock = 1; next }
    inblock && $0 ~ /^[[:space:]]*try:[[:space:]]*$/ { next }
    inblock && $0 ~ /^[[:space:]]+camerasrc\.set_property\("(af-mode", 2|ae-exposure-mode", 1|awb-mode", 5)\)[[:space:]]*$/ { next }
    inblock && $0 ~ /^[[:space:]]*except Exception:[[:space:]]*$/ { next }
    inblock && $0 ~ /^[[:space:]]+pass[[:space:]]*$/ { next }
    { inblock = 0; print }
  ' "$1" > "$1.tmp" && mv "$1.tmp" "$1"
}

restart_daemon() {
  [ -n "$RESTART_URL" ] || return 0
  curl -sS -m 10 -X POST "$RESTART_URL" >/dev/null || echo "The daemon did not take the restart at $RESTART_URL. Restart reachy-mini-daemon yourself, then check the camera again." >&2
}

if [ ! -f "$TARGET" ]; then
  echo "Camera source file is missing: $TARGET. Set AGENT_MEDIA_SERVER to the installed media_server.py path on the robot, then run camera-color.sh apply." >&2
  exit 1
fi

if [ "$MODE" = undo ]; then
  if ! grep -qF "$MARK" "$TARGET"; then
    echo "No camera color edit in $TARGET; nothing to undo."
    exit 0
  fi
  if [ ! -f "$BACKUP" ]; then
    echo "The backup $BACKUP is missing, so Pollen's original file cannot be restored. Reinstall the reachy_mini package to get Pollen's file back." >&2
    exit 1
  fi
  stripped="$TARGET.undo-stripped"
  cp -p "$TARGET" "$stripped"
  remove_block "$stripped"
  if diff -q <(grep -Ev '^[[:space:]]*(#|$)' "$stripped") <(grep -Ev '^[[:space:]]*(#|$)' "$BACKUP") >/dev/null; then
    cp -p "$BACKUP" "$TARGET"
    rm -f "$stripped"
    echo "Restored Pollen's original $TARGET from $BACKUP."
    restart_daemon
  else
    rm -f "$stripped"
    echo "The edited $TARGET does not match the backup $BACKUP once the kit block is removed. Compare the two files, then copy $BACKUP over $TARGET by hand or reinstall reachy_mini." >&2
    exit 1
  fi
  exit 0
fi

if ! grep -qF "$ANCHOR" "$TARGET"; then
  echo "No libcamerasrc line in $TARGET, so this build of Pollen has no CSI camera source. Update the kit or point AGENT_MEDIA_SERVER at the right file, then run camera-color.sh apply." >&2
  exit 1
fi

# The backup must be Pollen's file, never the edited one. With the kit block already in the file, keep the backup
# there is, or make one with the block taken out.
if ! grep -qF "$MARK" "$TARGET"; then
  cp -p "$TARGET" "$BACKUP"
elif [ ! -e "$BACKUP" ] || grep -qF "$MARK" "$BACKUP"; then
  cp -p "$TARGET" "$BACKUP"
  remove_block "$BACKUP"
fi
before="$(read_file "$TARGET")"
mode="$(awb_setting)"
pad="$(awk -v line="$(grep -nF "$ANCHOR" "$TARGET" | head -1 | cut -d: -f1)" 'NR==line { match($0, /[^\t ]/); print substr($0, 1, RSTART - 1) }' "$TARGET")"

remove_block "$TARGET"
if [ "$mode" = auto ]; then
  insert_block "$TARGET" "$pad" no
else
  insert_block "$TARGET" "$pad" yes
fi

after="$(read_file "$TARGET")"
if [ "$before" = "$after" ]; then
  echo "Camera color setup already matches $mode white balance; nothing changed."
  exit 0
fi

compile_log="$TARGET.compile.log"
if ! python3 -m py_compile "$TARGET" 2>"$compile_log"; then
  cp -p "$BACKUP" "$TARGET"
  echo "The edited $TARGET does not compile, so it was put back as it was. Read $(cat "$compile_log"), fix the file, then run camera-color.sh apply." >&2
  rm -f "$compile_log"
  exit 1
fi
rm -f "$compile_log"

echo "Applied $mode white balance to $TARGET."
restart_daemon
