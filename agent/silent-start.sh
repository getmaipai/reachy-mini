#!/bin/bash
# Make Pollen's chat app start without its spoken greeting.
# It copies the default personality into a personality of our own with a greeting that asks the
# model to stay quiet, and selects it for startup. Pollen's files are not changed. Safe to run again.
# AGENT_SILENT_START=0 in agent.env undoes it (back to the default personality and greeting).
KIT="$HOME/maipai-agent"
[ -f "$KIT/agent.env" ] && . "$KIT/agent.env"
CONF="$HOME/.config/reachy_mini/conversation_app"
NAME="silent_start"
if [ "${AGENT_SILENT_START:-1}" = "0" ]; then
  rm -f "$CONF/startup_settings.json"
  echo "silent start off"
  exit 0
fi
SRC=$(find /venvs/apps_venv -path "*reachy_talk_data/profiles/default/profile.md" 2>/dev/null | head -1)
[ -n "$SRC" ] || { echo "could not find the default personality"; exit 1; }
mkdir -p "$CONF/user_personalities/$NAME"
python3 - "$SRC" "$CONF/user_personalities/$NAME/profile.md" <<'PY'
import sys
src, dst = sys.argv[1:3]
text = open(src, encoding="utf-8").read()
greeting = 'greeting = "Call the idle_do_nothing tool now. When it returns, output nothing at all."'
if "\ngreeting = " not in text:
    text = text.replace("schema_version = 1\n", "schema_version = 1\n" + greeting + "\n", 1)
open(dst, "w", encoding="utf-8").write(text)
PY
printf '{\n  "profile": "user_personalities/%s"\n}\n' "$NAME" > "$CONF/startup_settings.json"
echo "silent start on"
