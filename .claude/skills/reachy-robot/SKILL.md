---
name: reachy-robot
description: Deploy, restart, test and read logs for MaiPai Agent on a Reachy Mini Wireless over SSH. Use before touching the robot or agent/agent_service.py.
---

# Work on the robot (MaiPai Agent)

Set once: `R="ssh -i ${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini} pollen@reachy-mini.local"`. The robot login is user `pollen` with the key file `~/.ssh/id_reachy_mini` (the file name only; the key never goes in the repo). `~/.ssh/config` on the owner's MacBook has a `reachy-mini` entry, so plain `ssh reachy-mini` works with no password; on another machine follow `docs/dev/agent/setup.md`. If the file is missing you are on another machine: do not try passwords; tell the owner to copy the key from the MacBook (`~/.ssh/id_reachy_mini`) or run the install from the MacBook.

## Read state
- Kit log: `$R 'grep -a -v "reachy-eyes\]" ~/maipai-agent/agent.log | tail -30'` (the log can hold binary bytes: always `grep -a`).
- Volume: `$R 'curl -s 127.0.0.1:8000/api/volume/current'`. App state: `/api/apps/current-app-status`. Daemon: `/api/daemon/status`.
- Wake word near misses: `~/maipai-agent/wake.log`. Chat app log lines are in the journal: `journalctl --no-pager --since "-10min" | grep -v -E "uvicorn.access|wireplumber"`.
- Eyes frozen: the log says "Reachy Mini Eyes not found" while `lsusb` lists 2e8a:10fc. Only a power-off of 2 minutes or more recovers it.

## Deploy a change to the kit
`scripts/agent-deploy.sh` holds a lock on the robot and waits while a conversation is open or closed less than 2 minutes ago (`~/maipai-agent/conversation.state`). Always send files through it, and restart the agent only after it has returned; never restart by hand while the owner is talking to the robot.
1. `scp agent/agent_service.py pollen@reachy-mini.local:maipai-agent/` (other files the same way; settings live in `~/maipai-agent/agent.env`).
2. Stop it: `for p in $(pgrep -f "^/home/pollen/maipai-agent/.venv/bin/python"); do kill $p; done`. Never `pkill -f` a pattern that also matches your own ssh command; it kills your session.
3. Start it: `ssh -f ... 'cd ~/maipai-agent; nohup setsid bash run.sh >/tmp/run.out 2>&1 </dev/null &'`. A plain background job dies with the session.
4. Verify: `ps -eo pid,args | grep "[k]it_service"` and the log shows "service start" then "volume set to".
Full install on a fresh robot: `AGENT_SSH_KEY=... bash agent/install.sh`.

## Test a wake without touching the robot
`POST 127.0.0.1:8000/api/apps/start-app/reachy_mini_conversation_app` starts the chat app; `/api/apps/stop-current-app` stops it. The app resets the volume to 62 and a manual start once preceded an eyes freeze, so test sparingly and read the log afterward. The camera works only while the app runs: grab frames with `/venvs/apps_venv/bin/python` and `ReachyMini(media_backend="default").media.get_frame_jpeg()`.

## Rules
- Repo first: every change on the robot lives in `agent/` and its docs in the same session. Deploy from the repo. Finish with `AGENT_SSH_KEY=... bash scripts/robot-drift.sh`, which must say "robot matches the repo". A one-off fix typed on the robot is a defect.
- Prove a fix on the robot (log line or API value) before saying it works.
- Cue sounds play through `POST /api/media/play_sound` with an absolute path, not `aplay` (the card is shared).
- Time intervals with `time.monotonic()`: the robot's clock can jump an hour after boot.
