#!/bin/bash
# Read-only status checks for a Reachy Mini robot. Every check prints one verdict line.
set -u
KIT="$HOME/maipai-agent"
API=http://127.0.0.1:8000
fail() { printf 'FAIL %s: %s\n' "$1" "$2"; }
pass() { printf 'PASS %s: %s\n' "$1" "$2"; }

card=''
for d in /sys/bus/usb/devices/*; do
  [ -r "$d/idVendor" ] && [ -r "$d/idProduct" ] || continue
  if [ "$(<"$d/idVendor")" = 38fb ] && [ "$(<"$d/idProduct")" = 1001 ]; then card="$d"; break; fi
done
channels=''
stream=''
for f in /proc/asound/card*/stream0; do [ -r "$f" ] && stream="$f" && break; done
if [ -n "$stream" ]; then
  channels=$(awk '/Capture:/ { c=1; next } c && /^[^[:space:]]/ { c=0 } c && /Channels:/ { sub(/.*Channels:[[:space:]]*/, ""); print; exit }' "$stream")
fi
if [ -n "$card" ]; then
  version=$(<"$card/bcdDevice")
  case "$version" in 0212|0214) pass 'firmware version' "USB bcdDevice $version" ;; *) fail 'firmware version' "USB bcdDevice $version is not a known kit image; run ~/maipai-agent/mic-firmware.sh standard or raw" ;; esac
else
  fail 'firmware version' 'audio USB device 38fb:1001 is missing; reconnect it, then run mic-firmware.sh status'
fi
case "$channels" in
  2|6) pass channels "$channels capture channels" ;;
  *) fail channels "found '${channels:-none}', expected 2 or 6; reconnect the audio device or flash standard/raw firmware" ;;
esac
if [ "$channels" = 6 ]; then
  sw=$(amixer -c 0 cget 'name=Headset Capture Switch' 2>/dev/null | awk -F= '/: values=/ {print $2}')
  if [[ "$sw" == 1,1,1,1,1,1 || "$sw" == on,on,on,on,on,on ]]; then pass mixer 'raw channels enabled'
  else fail mixer 'raw channel switches are off; run ~/maipai-agent/mic-firmware.sh apply'; fi
else
  pass mixer 'standard 2-channel firmware does not use raw mixer channels'
fi
if [ -n "$channels" ] && grep -q "channels $channels" "$HOME/.asoundrc" 2>/dev/null && grep -q 'pcm.reachymini_audio_src' "$HOME/.asoundrc"; then
  pass asoundrc "shared capture alias configured for $channels channels"
else
  fail asoundrc 'ALSA aliases do not match the card; run ~/maipai-agent/mic-firmware.sh apply'
fi
if pgrep -f 'maipai-agent/agent_service\.py' >/dev/null 2>&1; then pass 'kit running' 'agent_service.py is running'
else fail 'kit running' 'agent_service.py is not running; run ~/maipai-agent/run.sh and inspect agent.log'; fi
mode=$(sed -n 's/^AGENT_BRAIN_MODE=//p' "$KIT/agent.env" 2>/dev/null | tail -n1 | tr -d '"')
case "$mode" in stock|agent|home) pass 'brain mode' "$mode" ;; *) fail 'brain mode' 'AGENT_BRAIN_MODE is missing or invalid; set it in ~/maipai-agent/agent.env and run brain-mode.sh spark or home' ;; esac
state=$(curl -fsS -m2 "$API/api/state/full" 2>/dev/null || true)
asleep=0
if [ -n "$state" ]; then
  asleep=$(python3 -c 'import json,sys; p=(json.load(sys.stdin).get("head_pose") or {}); print(int(float(p.get("pitch",0))>0.3 and float(p.get("z",0)) < -0.03))' <<<"$state" 2>/dev/null || echo 0)
fi
if [ "$asleep" = 1 ]; then
  if pgrep -f 'maipai-agent/wake_listener\.py' >/dev/null 2>&1; then pass 'wake listener while asleep' 'listener is running'
  else fail 'wake listener while asleep' 'robot is asleep without a listener; check AGENT_WAKE_WORD and agent.log, then restart run.sh'; fi
else
  fail 'wake listener while asleep' 'robot is not asleep or daemon state is unavailable; check the daemon, then rerun this check while asleep'
fi
app=$(curl -fsS -m2 "$API/api/apps/current-app-status" 2>/dev/null)
app_rc=$?
if [ "$app_rc" -ne 0 ]; then
  fail 'no foreign app' 'could not read current app status; check the daemon, then rerun this check'
else
  app_state=$(python3 -c 'import json,sys; x=json.load(sys.stdin); print("none" if x is None else x.get("state", "unknown"))' <<<"$app" 2>/dev/null || echo unknown)
  if [ "$app_state" = unknown ]; then
    fail 'no foreign app' 'could not read current app status; check the daemon, then rerun this check'
  elif [ "$asleep" = 1 ] && [[ "$app_state" == running || "$app_state" == starting ]]; then
    fail 'no foreign app' "an app is $app_state while asleep; stop it with curl -X POST $API/api/apps/stop-current-app"
  else
    pass 'no foreign app' "current app state is ${app_state:-unknown}"
  fi
fi
actual=$(curl -fsS -m2 "$API/api/volume/current" 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin).get("volume", "unknown"))' 2>/dev/null || echo unknown)
expected=$(sed -n 's/^AGENT_VOLUME=//p' "$KIT/agent.env" 2>/dev/null | tail -n1 | tr -d '"')
expected=${expected:-100}
if [ "$actual" = "$expected" ]; then pass volume "speaker is at $actual (AGENT_VOLUME)"
else fail volume "speaker is at $actual, expected $expected; run ~/maipai-agent/default-volume.sh or set AGENT_VOLUME in agent.env"; fi
if lsusb 2>/dev/null | grep -qi '2e8a:10fc'; then pass 'eyes on USB' 'Reachy Eyes USB board is present'
else fail 'eyes on USB' "Reachy Eyes USB board 2e8a:10fc is missing; unplug the robot's power for 2 minutes, then check the eyes USB cable (the board is known to freeze)"; fi
