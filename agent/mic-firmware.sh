#!/bin/bash
set -euo pipefail

FW=/venvs/apps_venv/lib/python3.12/site-packages/reachy_mini/assets/firmware
BK="$HOME/audio-firmware-backup"

usb_device() {
  local device
  for device in /sys/bus/usb/devices/*; do
    [ -r "$device/idVendor" ] && [ -r "$device/idProduct" ] || continue
    if [ "$(<"$device/idVendor")" = 38fb ] && [ "$(<"$device/idProduct")" = 1001 ]; then
      printf '%s\n' "$device"
      return 0
    fi
  done
  return 1
}

capture_channels() {
  local stream
  for stream in /proc/asound/card*/stream0; do
    [ -r "$stream" ] || continue
    awk '/Capture:/ { in_capture=1; next }
      in_capture && /^[^[:space:]]/ { in_capture=0 }
      in_capture && /Channels:/ { sub(/.*Channels:[[:space:]]*/, ""); print; exit }' "$stream"
  done
}

wait_for_card() {
  for _ in {1..60}; do
    if usb_device >/dev/null && [[ "$(capture_channels || true)" =~ ^(2|6)$ ]]; then return 0; fi
    read -t 1 <> <(:) || true
  done
  echo 'USB audio card did not return with a supported 2 or 6 channel capture device within 60 seconds. Reconnect or power cycle it, then run mic-firmware.sh apply.' >&2
  return 1
}

write_asoundrc() {
  local channels="$1" tmp="$HOME/.asoundrc.new"
  cat > "$tmp" <<EOF_ASOUND
pcm.!default {
    type hw
    card 0
}
ctl.!default {
    type hw
    card 0
}
pcm.reachymini_audio_sink {
    type dmix
    ipc_key 4241
    slave {
        pcm "hw:0,0"
        channels 2
        period_size 256
        buffer_size 1024
        rate 16000
    }
    bindings {
        0 0
        1 1
    }
}
pcm.reachymini_audio_src {
    type dsnoop
    ipc_key 4242
    slave {
        pcm "hw:0,0"
        channels $channels
        rate 16000
        period_size 256
        buffer_size 1024
    }
    bindings {
        0 0
        1 1
    }
}
EOF_ASOUND
  if [ "$channels" -eq 6 ]; then
    cat >> "$tmp" <<'EOF_RAW'
pcm.reachymini_audio_raw {
    type dsnoop
    ipc_key 4242
    slave {
        pcm "hw:0,0"
        channels 6
        rate 16000
        period_size 256
        buffer_size 1024
    }
    bindings {
        0 2
        1 3
        2 4
        3 5
    }
}
EOF_RAW
  fi
  if ! cmp -s "$tmp" "$HOME/.asoundrc" 2>/dev/null; then mv "$tmp" "$HOME/.asoundrc"; else rm -f "$tmp"; fi
}

apply_setup() {
  wait_for_card
  local channels
  channels="$(capture_channels)"
  if [ "$channels" != 2 ] && [ "$channels" != 6 ]; then
    echo "Unsupported microphone capture channel count '$channels'. Install the standard 2-channel or raw 6-channel firmware, then run mic-firmware.sh apply." >&2
    return 1
  fi
  write_asoundrc "$channels"
  if [ "$channels" = 6 ]; then
    amixer -q -c 0 cset 'name=Headset Capture Switch' on,on,on,on,on,on
    amixer -q -c 0 cset 'name=Headset Capture Volume' 60,60,60,60,60,60
  fi
  echo "Applied ALSA setup for $channels capture channels."
}

print_status() {
  local device stream
  if device=$(usb_device); then
    printf 'bcdDevice: %s\n' "$(<"$device/bcdDevice")"
  else
    echo 'USB device 38fb:1001 was not found. Connect or power on the audio device, then check status again.'
  fi
  for stream in /proc/asound/card*/stream0; do
    [ -r "$stream" ] || continue
    awk '/Capture:/ { print; found=1; in_capture=1; next }
      in_capture && /^[^[:space:]]/ { in_capture=0 }
      in_capture && /Channels:/ { print; channels=1 }
      END { if (!found) exit 1 }' "$stream" || true
  done
}

MODE="${1:-}"
case "$MODE" in
  status) print_status ;;
  apply) apply_setup ;;
  raw|standard)
    if [ "$MODE" = raw ]; then
      image="$FW/reachymini_ua_io16_6ch_lin_v2.1.4.bin"
      channels=6
    elif [ -f "$BK/reachymini_ua_io16_lin_v2.1.2.bin" ]; then
      image="$BK/reachymini_ua_io16_lin_v2.1.2.bin"
      channels=2
    else
      image="$FW/reachymini_ua_io16_lin_v2.1.4.bin"
      channels=2
    fi
    if [ ! -f "$image" ]; then
      echo "Firmware image is missing: $image. Restore or install the Reachy Mini firmware file, then retry." >&2
      exit 1
    fi
    mkdir -p "$BK"
    if [ -e "$HOME/.asoundrc" ] && [ ! -e "$BK/asoundrc.orig" ]; then cp "$HOME/.asoundrc" "$BK/asoundrc.orig"; fi
    current_channels=$(capture_channels || true)
    current_bcd=''
    if device=$(usb_device); then current_bcd=$(<"$device/bcdDevice"); fi
    if [ "$current_channels" != "$channels" ] || { [ "$MODE" = raw ] && [ "$current_bcd" != 0214 ]; }; then
      dfu_output=$(dfu-util -R -e -a 1 -D "$image" 2>&1) && dfu_status=0 || dfu_status=$?
      if { [ "$dfu_status" -ne 0 ] && [ "$dfu_status" -ne 251 ]; } || [[ "$dfu_output" != *'Download done'* ]]; then
        echo 'Firmware download failed. Check the device connection and firmware image, then retry.' >&2
        exit 1
      fi
      echo 'Firmware flash completed; waiting for the audio card to return.'
    fi
    wait_for_card
    if [ "$(capture_channels)" != "$channels" ]; then
      echo "Firmware returned with $(capture_channels) capture channels, expected $channels. Check the firmware image and device, then run mic-firmware.sh status." >&2
      exit 1
    fi
    apply_setup
    if pgrep -f 'maipai-agent/agent_service\.py' >/dev/null 2>&1 && [ "$(. "$HOME/maipai-agent/agent.env" 2>/dev/null; printf '%s' "${AGENT_BRAIN_MODE:-stock}")" != stock ]; then
      curl -sS -m5 -X POST http://127.0.0.1:8000/api/apps/stop-current-app >/dev/null || echo 'Could not stop Pollen\x27s startup app. If you restart the daemon, stop its startup app afterward so the kit can use the wake word.' >&2
    fi
    echo "If audio does not recover, restart reachy-mini-daemon. The restart may start Pollen's startup app; when the kit owns the robot, stop it with: curl -X POST http://127.0.0.1:8000/api/apps/stop-current-app"
    print_status
    ;;
  *) echo 'Usage: mic-firmware.sh raw|standard|apply|status' >&2; exit 2 ;;
esac
