#!/bin/bash
# Set the speaker volume once the Reachy daemon is up after boot.
# The level comes from KIT_VOLUME in kit.env (100 if unset, the same default as the kit).
KIT="$HOME/maipai-kit"
[ -f "$KIT/kit.env" ] && . "$KIT/kit.env"
VOLUME="${KIT_VOLUME:-100}"
for _ in $(seq 1 90); do
  curl -s -m2 http://127.0.0.1:8000/api/volume/current >/dev/null && break
  sleep 2
done
sleep 20   # let the startup app finish its own audio setup first
curl -s -m5 -X POST http://127.0.0.1:8000/api/volume/set \
  -H "Content-Type: application/json" -d "{\"volume\": $VOLUME}"
echo
