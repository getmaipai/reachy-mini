#!/bin/bash
# Move a robot installed as ~/maipai-kit to ~/maipai-agent. Runs on the robot; safe to run again.
# A link stays at the old path, so root helpers and boot jobs that name it keep working.
set -euo pipefail
OLD="$HOME/maipai-kit"
NEW="$HOME/maipai-agent"
if [ ! -d "$OLD" ] || [ -L "$OLD" ]; then
  # A new robot needs the link too: the installed root helper reads rule files only by the old folder name.
  [ -e "$OLD" ] || [ -L "$OLD" ] || ln -s maipai-agent "$OLD"
  exit 0
fi
if [ -e "$NEW" ]; then
  echo "Both $OLD and $NEW exist, so nothing was moved. Keep the folder with your settings, remove the other, then install again." >&2
  exit 1
fi
for name in kit_service.py wake_listener.py home_client.py; do
  pkill -f "maipai-kit/$name" 2>/dev/null || true
done
mv "$OLD" "$NEW"
ln -s maipai-agent "$OLD"
if [ -f "$NEW/kit.env" ]; then
  sed -e 's/^KIT_AGENT=/AGENT_BODY_API=/' -e 's/^KIT_/AGENT_/' -e 's/^AGENT_BRAIN_MODE=spark/AGENT_BRAIN_MODE=agent/' \
    "$NEW/kit.env" > "$NEW/agent.env"
  rm -f "$NEW/kit.env"
fi
if [ -f "$NEW/kit.log" ]; then mv "$NEW/kit.log" "$NEW/agent.log"; fi
rm -f "$NEW/kit_service.py"
# only write the job list when it names the old folder
if jobs=$(crontab -l 2>/dev/null) && [[ $jobs == */maipai-kit/* ]]; then
  printf '%s\n' "$jobs" | sed 's#/maipai-kit/#/maipai-agent/#g' | crontab -
fi
echo "Moved $OLD to $NEW."
