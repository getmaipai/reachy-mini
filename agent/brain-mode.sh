#!/bin/bash
# Select Stock (Pollen as shipped), Agent (MaiPai behavior with Pollen's chat app) or Home (Agent, and MaiPai Home answers:
# the wake word starts no chat app, the resident home_client.py streams to Home). Home needs AGENT_HOME_URL in agent.env and one pairing (home_pair.py).
set -euo pipefail
KIT="$HOME/maipai-agent"
CONF="$HOME/.config/reachy_mini/conversation_app"
ORIG="$KIT/originals"
MODE="${1:-}"
# spark is the old name of the agent mode and still works.
case "$MODE" in
  stock|home) ;;
  agent|spark) MODE=agent ;;
  *) echo "usage: brain-mode.sh stock|agent|home" >&2; exit 2 ;;
esac
mkdir -p "$ORIG"
cd "$KIT"      # the helpers below (python -c "import agent_service") need the kit as the working folder, wherever this was run from

settings_is_agent() { grep -q 'silent_start' "$1"; }
crontab_has_agent() { grep -Eq 'maipai-agent/(run|default-volume)\.sh' "$1"; }

save_once() {
  local src="$1" name="$2"
  if [ -e "$src" ] && [ ! -e "$ORIG/$name" ]; then cp -p "$src" "$ORIG/$name"; fi
}
restore_file() {
  local name="$1" dest="$2"
  if [ -e "$ORIG/$name" ]; then mkdir -p "$(dirname "$dest")"; cp -p "$ORIG/$name" "$dest.new"; mv "$dest.new" "$dest"
  else rm -f "$dest"; fi
}

if [ -e "$ORIG/startup_settings.json" ] && settings_is_agent "$ORIG/startup_settings.json"; then rm -f "$ORIG/startup_settings.json"; fi
if [ -e "$ORIG/crontab" ] && crontab_has_agent "$ORIG/crontab"; then rm -f "$ORIG/crontab"; fi

if [ -e "$CONF/startup_settings.json" ] && ! settings_is_agent "$CONF/startup_settings.json"; then
  save_once "$CONF/startup_settings.json" startup_settings.json
fi
save_once "$KIT/wake_up.wav.original" wake_up.wav.original
if [ ! -e "$ORIG/crontab" ]; then
  tmp="$ORIG/crontab.new"
  if crontab -l > "$tmp" 2>/dev/null; then
    if ! crontab_has_agent "$tmp"; then mv "$tmp" "$ORIG/crontab"; else rm -f "$tmp"; fi
  else
    rm -f "$tmp"
  fi
fi

if [ "$MODE" = stock ]; then
  # Stop every process that can borrow the microphone, control eyes, play cues, or force volume.
  pkill -f 'maipai-agent/(agent_service|wake_listener|home_client)\.py' 2>/dev/null || true
  pkill -f '^.venv/bin/python eyes_service' 2>/dev/null || true
  if [ -e "$ORIG/crontab" ]; then
    current="$ORIG/crontab.current"
    user_current="$ORIG/crontab.user-current"
    if ! crontab -l > "$current" 2>/dev/null; then
      rm -f "$current" "$user_current"
      echo "brain-mode: could not read the current crontab; no cron changes were made. Check crontab access, then run brain-mode.sh stock again" >&2
      exit 1
    fi
    grep -Ev 'maipai-agent/(run|default-volume)\.sh' "$current" > "$user_current" || true
    if ! grep -Fvx -f "$ORIG/crontab" "$user_current" | grep -q .; then
      if ! crontab "$ORIG/crontab" 2>/dev/null; then
        rm -f "$current" "$user_current"
        echo "brain-mode: could not restore saved crontab; the current crontab was kept. Restore $ORIG/crontab manually with 'crontab $ORIG/crontab' after fixing the problem" >&2
        exit 1
      fi
    else
      # The saved copy is stale. Keep newer user jobs and remove only agent entries.
      tmp="$ORIG/crontab.clean"
      grep -Ev 'maipai-agent/(run|default-volume)\.sh' "$current" > "$tmp" || true
      if [ -s "$tmp" ]; then
        if ! crontab "$tmp" 2>/dev/null; then
          rm -f "$current" "$tmp"
          echo "brain-mode: could not remove agent crontab entries; the current crontab was kept. Remove maipai-agent/run.sh and maipai-agent/default-volume.sh lines manually" >&2
          exit 1
        fi
      else
        if ! crontab -r 2>/dev/null; then
          rm -f "$current" "$tmp"
          echo "brain-mode: could not clear agent crontab entries; the current crontab was kept. Remove maipai-agent/run.sh and maipai-agent/default-volume.sh lines manually" >&2
          exit 1
        fi
      fi
      rm -f "$tmp" "$current" "$user_current"
    fi
    rm -f "$current" "$user_current"
  else
    tmp="$ORIG/crontab.clean"
    { crontab -l 2>/dev/null || true; } | grep -Ev 'maipai-agent/(run|default-volume)\.sh' > "$tmp" || true
    if [ -s "$tmp" ]; then crontab "$tmp"; else crontab -r 2>/dev/null || true; fi
    rm -f "$tmp"
    curl -s -m5 -X POST http://127.0.0.1:8000/api/volume/set -H "Content-Type: application/json" -d '{"volume": 62}' >/dev/null || echo "brain-mode: could not set volume 62; set it in the robot's settings page" >&2
  fi
  # Stock gets Pollen's chat app back as the daemon's startup app (Home mode clears it: see startup_lockout.py).
  curl -s -m5 -X PUT http://127.0.0.1:8000/api/apps/startup-app -H "Content-Type: application/json" -d '{"startup_app": "reachy_mini_conversation_app"}' >/dev/null || echo "brain-mode: could not restore the daemon's startup app; set it in the robot's settings page" >&2
  restore_file startup_settings.json "$CONF/startup_settings.json"
  if [ -f "$ORIG/wake_up.wav.original" ] && [ "${AGENT_MODE_TEST:-}" != 1 ]; then
    cp -p "$ORIG/wake_up.wav.original" "$KIT/wake_up.wav.original"
    "$KIT/.venv/bin/python" -c 'import agent_service; agent_service.restore_wake_sound()'
  fi
  for hook in "$KIT"/system/[0-9][0-9]-*.sh; do
    [ -f "$hook" ] || continue
    case "$(basename "$hook")" in 10-telemetry-off.sh) continue ;; esac
    KIT="$KIT" bash "$hook" undo || echo "brain-mode: could not undo $(basename "$hook"); check the robot's system settings" >&2
  done
  if [ -f "$KIT/agent.env" ]; then sed -i.bak '/^AGENT_BRAIN_MODE=/d' "$KIT/agent.env"; printf 'AGENT_BRAIN_MODE=stock\n' >> "$KIT/agent.env"; rm -f "$KIT/agent.env.bak"; fi
  if [ -f "$KIT/move-clock.sh" ]; then   # no restart of its own: the camera undo below restarts the daemon
    AGENT_DAEMON_RESTART_URL= bash "$KIT/move-clock.sh" undo || echo "brain-mode: the move clock edit was not undone. Run ~/maipai-agent/move-clock.sh undo to see why" >&2
  fi
  # Last, because it restarts the daemon that the steps above still call.
  if [ -f "$KIT/camera-color.sh" ]; then
    bash "$KIT/camera-color.sh" undo || echo "brain-mode: the camera edit was not undone. Run ~/maipai-agent/camera-color.sh undo to see why" >&2
  fi
else
  if [ -f "$KIT/agent.env" ]; then sed -i.bak '/^AGENT_BRAIN_MODE=/d' "$KIT/agent.env"; printf 'AGENT_BRAIN_MODE=%s\n' "$MODE" >> "$KIT/agent.env"; rm -f "$KIT/agent.env.bak"; fi
  if [ "$MODE" = home ]; then
    curl -s -m5 -X PUT http://127.0.0.1:8000/api/apps/startup-app -H "Content-Type: application/json" -d '{"startup_app": null}' >/dev/null || echo "brain-mode: could not clear the daemon's startup app; the kit clears it when it starts" >&2
    grep -Eq '^AGENT_HOME_URL="?[a-z]' "$KIT/agent.env" 2>/dev/null || echo "brain-mode: AGENT_HOME_URL is not set in $KIT/agent.env, so the robot cannot reach Home yet. Add AGENT_HOME_URL=http://<Home address>:8787, then run brain-mode.sh home again" >&2
    [ -s "$HOME/.config/maipai/reachy-duplex-token" ] || echo "brain-mode: this robot is not paired with Home yet. Run $KIT/.venv/bin/python $KIT/home_pair.py and approve the code in Home" >&2
  fi
  { crontab -l 2>/dev/null | grep -Ev 'maipai-agent/(run|default-volume)\.sh' || true; echo "@reboot $KIT/run.sh"; echo "*/5 * * * * $KIT/run.sh"; echo "@reboot $KIT/default-volume.sh >> $KIT/volume.log 2>&1"; } | crontab -
  [ ! -x "$KIT/silent-start.sh" ] || bash "$KIT/silent-start.sh"
  for hook in "$KIT"/system/[0-9][0-9]-*.sh; do [ ! -f "$hook" ] || KIT="$KIT" bash "$hook" apply; done
  if [ "${AGENT_MODE_TEST:-}" != 1 ]; then
    # A running kit keeps the mode it started with: stop it and wait for its lock (the wake listener inherits the lock), then start it.
    if pgrep -f 'maipai-agent/agent_service\.py' >/dev/null 2>&1; then
      pkill -f 'maipai-agent/(agent_service|wake_listener|home_client)\.py' 2>/dev/null || true
      for _ in 1 2 3 4 5 6 7 8 9 10; do flock -n /tmp/maipai-agent.lock true 2>/dev/null && break; sleep 1; done
    fi
    setsid nohup "$KIT/run.sh" >/dev/null 2>&1 < /dev/null 3>&- 4>&- &
  fi
fi
echo "brain mode: $MODE (Pollen usage telemetry remains off)"
