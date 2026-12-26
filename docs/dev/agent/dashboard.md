---
title: "Run the Reachy dashboard"
type: how-to
audience: developer
---
# Run the Reachy dashboard

The dashboard is a web page on your computer that shows the robot and changes the MaiPai Agent kit's mode and settings over SSH. It is developer tooling from `host/`, not part of the MaiPai Agent install.

## Before you start

- [MaiPai Agent](../../user/agent/install.md) is installed on the robot.
- Your computer reaches the robot with the SSH key `~/.ssh/id_reachy_mini`. Set `AGENT_SSH_KEY` to use another key.
- `uv` is installed.

## Start it

1. Build and install the host on this computer.

```bash
bash scripts/host-deploy.sh host
```

2. Start the dashboard. It prints its address.

```bash
bash scripts/dashboard-run.sh start
```

3. Open the address on this computer as `http://127.0.0.1:8650/`.

Use `status` to check it and `stop` to stop it. Set `MAIPAI_REACHY_DAEMON_HOST` if the robot is not `reachy-mini.local`.

## Pages

| Page | What it does |
|---|---|
| `/` | The robot card (online, mode, volume), shortcuts and a Get started list while a step is open |
| `/control` | Live head, body and antenna positions, the move buttons and the usage analytics choice |
| `/robot` | MaiPai Agent status, the mode (Stock, MaiPai Agent or MaiPai Home) and six kit settings |
| `/brain` | Stock or Local Mini. It also switches the robot's MaiPai Agent mode to match |
| `/settings` | Settings shared with other MaiPai bots. Several belong to the `host/` code, which is not available yet |

## Who can change the robot

Open the dashboard at `127.0.0.1`. The robot pages and their changes are refused from any other computer on your network.

## Settings it writes

The robot page edits `~/maipai-agent/agent.env` and leaves your other lines alone. [MaiPai Agent settings](../../user/agent/settings.md) explains each one. Saving restarts the kit unless the mode is Stock.

The AI, Listening engine and Speaking engine rows (and their search hits) show the kit's real mode: Stock, MaiPai Agent or MaiPai Home, from the `brain` field of `/api/home`. They never read the Local host's own brain config, so "MaiPai Mini AI" does not appear while Local is not available. The AI page marks a path "In use now" through the shared `BRAIN_NOW` seam (bot-host 0.32.3): Stock and Home are paths of that page; MaiPai Agent is none, so nothing is marked and "Now running: MaiPai Agent" shows above the list. A robot that does not answer reads "Robot not reachable"; another computer sees no label, because only the local admin triggers the ssh trip. `AgentRobot.status()` reuses one ssh answer for 4 seconds, so several rows cost one trip.

The Voice and AI pages are one plain card each, written for the kit's real mode (`MODE_CARDS` in `reachy_dashboard/__init__.py`, sent as `brain.card` by `/api/home`). Home: voice, listening and the AI are set in MaiPai Home, and the robot itself listens for "Hey Reachy". MaiPai Agent and Stock: Pollen's app listens, speaks and thinks in the cloud; in MaiPai Agent mode the kit adds the wake word. Items that need the `host/` code (voice downloads, the wake word maker, the Mini AI panel, Interpreter, Language coach, Web search, Keep the host running) are not shown, because Local is not available yet. The Get started list names the Robot page, where the mode is chosen.

Home mode is offered only when the robot's `brain-mode.sh` accepts it. Pair the robot with Home first.

## Related pages

- [MaiPai Agent: developer notes](index.md)
- [Local AI without MaiPai Home: developer notes](../local-ai/index.md)
