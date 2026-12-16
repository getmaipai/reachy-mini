#!/usr/bin/env bash
# Intent: run the live Reachy build status page on this Mac: a launchd job (com.maipai.reachy-status) that refreshes the facts every 120 s and serves them on 127.0.0.1 only.
# Usage: bash scripts/status-heartbeat.sh install | remove | status     (touches only its own plist and ~/.local/share/reachy-status)
# Placement: repo tooling. Undo: `remove`. Log: ~/Library/Logs/reachy-status.log. Read only toward the repo and the robot. Address: http://127.0.0.1:47321/
cd "$(dirname "$0")/.." || exit 2
label=com.maipai.reachy-status; plist="$HOME/Library/LaunchAgents/$label.plist"; app="$HOME/.local/share/reachy-status"; port=47321
case "${1:-status}" in
install)
  common="$(git rev-parse --path-format=absolute --git-common-dir)"; repo="$(dirname "$common")"
  mkdir -p "$app/scripts/robot" "$app/state"
  cp scripts/status-push.sh scripts/status-page.html "$app/scripts/"
  cp scripts/robot/status_collect.py scripts/robot/status_server.py "$app/scripts/robot/"
  cat > "$plist" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>$label</string>
<key>ProgramArguments</key><array><string>/usr/bin/python3</string><string>-I</string><string>$app/scripts/robot/status_server.py</string>
<string>$port</string><string>$app/state</string><string>$repo</string><string>$app/scripts/status-push.sh</string><string>$app/scripts/status-page.html</string></array>
<key>EnvironmentVariables</key><dict><key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string><key>HOME</key><string>$HOME</string></dict>
<key>KeepAlive</key><true/><key>RunAtLoad</key><true/>
<key>StandardOutPath</key><string>$HOME/Library/Logs/reachy-status.log</string>
<key>StandardErrorPath</key><string>$HOME/Library/Logs/reachy-status.log</string>
</dict></plist>
PL
  launchctl bootout "gui/$(id -u)/$label" 2>/dev/null
  launchctl bootstrap "gui/$(id -u)" "$plist" && echo "installed $label; page at http://127.0.0.1:$port/";;
remove)
  launchctl bootout "gui/$(id -u)/$label" 2>/dev/null; rm -f "$plist"; rm -rf "$app"; echo "removed $label";;
status)
  launchctl print "gui/$(id -u)/$label" >/dev/null 2>&1 && echo "heartbeat: running at http://127.0.0.1:$port/" || echo "heartbeat: not installed";;
*) echo "usage: status-heartbeat.sh install|remove|status"; exit 2;;
esac
