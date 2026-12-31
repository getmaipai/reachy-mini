---
title: "Updating Pollen software and audio firmware with MaiPai Agent"
type: reference
audience: developer
---
# Updating Pollen software and audio firmware with MaiPai Agent

Pollen software updates can replace audio settings, and audio firmware can change the capture channel count. MaiPai Agent repairs the ALSA setup each time its service starts. After any Pollen software update or audio firmware flash, reinstall the kit and run its read-only checks.

## Update steps

1. From the computer that manages the robot, run `bash agent/install.sh [robot-host]`. Omit the host to use `reachy-mini.local`. This places the same files as a deploy (same list, same hash check, same stamp; no hooks), preserves `agent.env`, and starts the selected brain mode.
2. Check the result on the robot: `ssh pollen@reachy-mini.local 'bash ~/maipai-agent/check.sh'`. Every line is a PASS or FAIL with a suggested fix. Resolve each FAIL and run the check again.
3. If the microphone firmware itself changed, inspect it with `ssh pollen@reachy-mini.local 'bash ~/maipai-agent/mic-firmware.sh status'`. Use `raw` or `standard` only when intentionally selecting firmware. `apply` only detects the installed 2- or 6-channel firmware and repairs `~/.asoundrc` and, for six channels, enables the raw mixer channels.

For audio that remains unavailable after a flash, restart `reachy-mini-daemon` only if needed. A daemon restart may launch Pollen's configured startup app. When MaiPai Agent owns the robot, stop that app afterward with `curl -X POST http://127.0.0.1:8000/api/apps/stop-current-app`; the running kit will then restore its asleep wake listener.

## What survives

- `~/maipai-agent/agent.env` is kept by `install.sh`. It retains the brain mode, volume and other owner settings.
- The audio firmware is not flashed by `install.sh`; it remains as installed. `mic-firmware.sh apply` makes the aliases match its current channel count.
- `~/audio-firmware-backup` and the kit's saved Pollen startup files remain on the robot.
- A Pollen update may replace audio configuration or change daemon behavior. Reinstalling MaiPai Agent reapplies the kit files and the next service start repairs audio configuration. The `check.sh` results show what still needs attention.
