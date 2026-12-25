---
title: "Set up a computer to manage the robot"
type: reference
audience: developer
---
# Set up a computer to manage the robot

How a computer, and a Claude session on it, logs in to the robot with no password, deploys the kit and checks that the robot matches this repo. Written 2026-12-09.

## One-time login setup

1. Make the key: `ssh-keygen -t ed25519 -f ~/.ssh/id_reachy_mini -N ""`. No passphrase, so a session can use it without prompting.
2. Put it on the robot: `ssh-copy-id -i ~/.ssh/id_reachy_mini.pub pollen@reachy-mini.local`. This is the only time a password is typed (Pollen's setup guide gives it).
3. Add a block to `~/.ssh/config` so a plain `ssh reachy-mini` or `ssh pollen@reachy-mini.local` works with no `-i` and no agent:

```text
Host reachy-mini reachy-mini.local
    HostName reachy-mini.local
    User pollen
    IdentityFile ~/.ssh/id_reachy_mini
    IdentitiesOnly yes
    ConnectTimeout 10
```

4. Test: `ssh -o BatchMode=yes reachy-mini echo ok`. BatchMode fails instead of asking for a password, which is what a Claude session needs to see.

The private key never goes in the repo. Only its file name appears in `CLAUDE.md`, the `reachy-robot` skill and the scripts.

## A second computer

Copy `~/.ssh/id_reachy_mini` over a trusted channel, or make a second key on that computer and run `ssh-copy-id` from a computer that already has access. Then repeat step 3.

## What a session can and cannot do

- **Can:** read logs and the daemon API, copy files, restart the kit, start and stop the chat app, run `scripts/robot-drift.sh`. None of this needs `sudo`.
- **Cannot:** `sudo` on the robot asks for a password. We left that alone on purpose. Passwordless `sudo` would let anyone with the key change the system. Add it only if a task truly needs it.

## Deploy and check

1. Edit `agent/` in the repo first.
2. Deploy: `bash scripts/agent-deploy.sh` runs the offline tests (`bash scripts/verify.sh agent`), sends `agent/` with SHA-256 hashes, keeps the files it replaces, restarts the kit and stamps `~/maipai-agent/DEPLOYED` with the commit. Undo it with `bash scripts/agent-deploy.sh --rollback`; check the hashes with `--verify`. `agent/install.sh` is only for a first install or a rebuilt venv (it installs the exact pins in `agent/requirements.lock`). Files named `agent/system/NN-name.sh` are hooks (`apply`, `undo`, `pre-deploy`, `post-deploy`); `--undo NN-name` runs one hook's undo. Prove the deploy path itself with `bash scripts/verify.sh agent-deploy` (about 15 seconds, restarts the kit three times).
3. Prove it on the robot, then run `bash scripts/robot-drift.sh`. It must print `robot matches the repo`.
4. Update the docs and land with `bash scripts/land.sh`.

## Ports, telemetry and the host computer

- `agent/system/10-telemetry-off.sh` turns Pollen's usage telemetry off through the daemon (`PUT /api/telemetry`); `--undo 10-telemetry-off` turns it back on.
- `agent/system/20-ports.sh` lets only the computers in `MAIPAI_REACHY_ADMIN_ADDRESSES` (and the hub in `MAIPAI_REACHY_HUB_ADDRESS`) reach SSH, port 8000 and port 7860. Set both in the environment of the computer that runs `agent-deploy.sh`; `MAIPAI_REACHY_ADMIN_ADDRESSES` is a space-separated list, and it must include the hub's tailnet address (its `100.x` address from `tailscale ip -4`) so the hub reaches SSH and the API over Tailscale (checked 2026-12-24: port 8000 and SSH answer from the hub's tailnet address); the deploy writes them into the robot's `agent.env`. The deploy refuses without an admin address. New rules lift themselves after 180 seconds until `bash scripts/verify.sh robot-ports` proves SSH still works and confirms them. Undo: `bash scripts/agent-deploy.sh --undo 20-ports`.
- The host runs on the computer, not the robot (decision 0007): `bash scripts/host-deploy.sh host` installs a release and `--rollback` returns to the one before; `reachy-mini status` then reads the robot's daemon. Prove it with `bash scripts/verify.sh host-reach`.

## Journal, Wi-Fi power save and the link watchdog

- `agent/system/30-journal.sh` makes the robot's system journal persistent (200 MB cap), so an outage leaves logs. `bash scripts/verify.sh robot-journal` proves the config; `ROBOT_JOURNAL_REBOOT=1` adds a software-reboot proof and is run only when someone can power-cycle the robot. The kit and wake logs keep their last 1 MB past 5 MB (`agent/run.sh`).
- `agent/system/40-wifi-powersave.sh` turns Wi-Fi power save off (default and each saved profile); undo restores the default. `bash scripts/verify.sh robot-wifi` reads the setting back and pings the gateway for 60 s (loss 0, p95 50 ms, max 150 ms). Turning power save off did not cure stalls on another robot (L-02-18), so it is one cause removed, not the whole class (NW1).
- `agent/link_watchdog.py` checks the gateway (and `AGENT_BRAIN_ADDRESS`) every 30 s and logs it. Gateway gone 120 s: `nmcli device reconnect wlan0`; still gone 120 s later and `AGENT_WIFI_FALLBACK` set: `nmcli connection up` that name; 10 minutes of cooldown after any action; it stands down when the gateway answers. It never scans or roams. `bash scripts/verify.sh robot-link` proves it with a dry run and a throwaway firewall table; the real `nmcli` commands are not run by the proof.
- After an outage, run `bash scripts/robot-postmortem.sh` first; it only reads.

## Every file involved

| File | What it is |
|---|---|
| `scripts/agent-deploy.sh`, `agent/deploy-remote.sh` | The stamped deploy, its kept copy (`~/maipai-agent/.prev`) and rollback |
| `agent/requirements.lock` | Exact versions of the kit's Python packages on the robot |
| `agent/install.sh` | Installs or updates the kit over SSH, sets cron, creates the silent personality |
| `agent/agent_service.py` | The service on the robot: eyes, auto-sleep, wake cues, volume hold, wake word control |
| `agent/wake_listener.py` | Listens for "Hey Reachy" while the robot sleeps |
| `agent/silent-start.sh` | Makes the chat app start without a spoken greeting |
| `agent/default-volume.sh` | Sets the volume at boot |
| `agent/run.sh` | Starts the service (cron runs it at boot and every 5 minutes) |
| `agent/agent.env.example` | Every setting, with comments; the robot keeps its own `agent.env` |
| `scripts/robot-drift.sh` | Says whether the robot matches `agent/` |
| `.claude/skills/reachy-robot/SKILL.md` | Recipes for Claude sessions |
| `CLAUDE.md`, `AGENTS.md` | The rules every session reads first |

On the robot, the kit lives in `~/maipai-agent` (logs `agent.log` and `wake.log`, settings `agent.env`, cue sounds in `sounds/`, the original wake tone in `wake_up.wav.original`).

## Outbound traffic guard (hook `50-egress`)

Set `MAIPAI_REACHY_ROUTER_ADDRESS` (your router's IP, for DNS and time) and `MAIPAI_REACHY_HUB_ADDRESS` on the computer, then deploy. `AGENT_EGRESS_MODE` is `stock` by default, which loads no drop rule, so a deploy changes nothing. Set `AGENT_EGRESS_MODE=closed` to drop everything that leaves the home network except the brain computer, DNS and time. Closed rules lift themselves after 180 s (set `AGENT_EGRESS_LIFT_S` to change it; the outbound check uses 420) until `scripts/verify-robot-egress.sh` confirms them. Undo: `bash scripts/agent-deploy.sh --undo 50-egress`. Not yet proven on a robot: see `docs/design/reachy-experience/proofs-needing-owner.md`.
