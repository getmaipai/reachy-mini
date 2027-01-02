---
title: "MaiPai Agent: developer notes"
type: reference
audience: developer
---
# MaiPai Agent: developer notes

MaiPai Agent is the interim kit that runs on a stock Reachy Mini Wireless today. It is the only part of this repo that is tested on a real robot. The code is in [`agent/`](https://github.com/getmaipai/reachy-mini/tree/main/spark); how to install and use it is in the [user guide](../../user/agent/index.md).

**Status:** working, verified on one robot on 2026-12-09 (ReachyMiniOS 0.2.7, daemon 1.16.0, conversation app 1.3.1). It is not local AI: Pollen's conversation app sends the voice to a cloud service. The full local brain is [the `host/` code](../local-ai/index.md), which is not available yet.

## Pages

| Page | What it covers |
|---|---|
| [Eye behavior map](eyes-behavior-map.md) | Every emotion family and color the kit sends to the eyes |
| [Eyes wire protocol](eyes-wire-protocol.md) | The serial commands the eyes board accepts |
| [Set up a computer to manage the robot](setup.md) | Passwordless SSH, deploy, drift check, every file involved |
| [Wi-Fi networks and roaming](wifi.md) | Saved networks, what we measured, the roaming attempt that failed, what other sources say |
| [Design lessons](design-lessons.md) | What testing on a real robot taught us, and what the `host/` code must do about it |
| [Run the Tailscale robot window](robot-window-checklist.md) | The one-sitting checklist for the four proofs that need the robot on and a person in the room |
| [Robot heat and microphone baseline](robot-baseline.md) | Measured temperature, CPU, throttle flags and microphone settings |
| [Updating Pollen software and audio firmware](updating.md) | Reinstall, repair audio setup and check the robot after updates |

## Parts

| File | Job |
|---|---|
| `agent_service.py` | The service. Polls the daemon once a second, runs boot-to-chat, auto-sleep, the wake listener and the eyes |
| `wake_listener.py` | Listens for "Hey Reachy" with `arecord` and onnxruntime; prints `WAKE <score>` |
| `silent-start.sh` | Makes the chat app start without its greeting (a copy of the default personality with a quiet greeting) |
| `default-volume.sh` | Sets the speaker volume once at boot |
| `mic-firmware.sh` | Flashes or reapplies the 2- or 6-channel microphone setup |
| `check.sh` | Read-only robot checks for MaiPai Agent, audio and Eyes state |
| `run.sh` | Starts the service under a lock so cron can restart it safely |
| `system/hang-guard.py` | Ends a service that hangs or passes its memory cap, so cron starts a fresh one |
| `install.sh` | Places the files a deploy would (through `agent-deploy.sh --files-only`), builds a venv, downloads the models, adds the cron lines |
| `agent.env.example` | The settings (copied once to `agent.env`) |

## How it works

- `agent_service.py` reads the head pose from the daemon (`/api/state/full`) to know asleep from awake, and Pollen's journal to know which emotion, dance or speech is happening.
- **Sleep:** after `AGENT_AUTO_SLEEP_MIN` quiet minutes it calls `stop-current-app`, then `goto_sleep`. While asleep it releases the microphone (`POST /api/media/release`) and runs `wake_listener.py`.
- **Wake:** on `WAKE` it stops the listener, hands the microphone back (`/api/media/acquire`), sets the volume, then calls `/api/apps/start-app/reachy_mini_conversation_app`. The app plays Pollen's wake-up move. An antenna touch also wakes it.
- **Wake word:** `wake_listener.py` reads 16 kHz mono audio with `arecord` and runs the openWakeWord feature models plus the "Hey Reachy" head with onnxruntime. Reading the sound card directly costs about 22% of one core; Pollen's WebRTC stream costs about 1.5 cores because it carries video. Near misses (score 0.2 up to the threshold) go to `wake.log` for tuning.
- **Silent start:** see [The default personality](../stock-robot/default-personality.md#how-maipai-agent-makes-the-start-silent).
- **Volume:** set before the chat app starts and 20 seconds after, because the app can start at Pollen's default of 62%.
- **Eyes:** the service imports the eyes creator's library at a pinned commit, sends only what changed, checks `STATUS` every 5 seconds, and dims the eyes in a dark room (camera sensor exposure).

Logs on the robot: `~/maipai-agent/agent.log` and `~/maipai-agent/wake.log`.

## Rules the kit follows

- It changes two Pollen files. `move-clock.sh` clamps the time in `utils/interpolation.py` so a move cannot fail at its last step (see [design lessons](design-lessons.md)). `camera-color.sh` edits `media_server.py` at service start for white balance, focus and exposure, and keeps `media_server.py.maipai-orig`. `brain-mode.sh stock` runs `camera-color.sh undo`, which puts that copy back and restarts the daemon, and only when the current file is the kit's own edit. `spark` and `home` apply it again when the service starts. Pollen's wake tone plays as shipped (see [design lessons](design-lessons.md)). It reads the daemon API and journal and calls the same API the dashboard uses. The silent-start personality is a user personality in Pollen's own user folder.
- Orphaned listeners are killed at start; the listener exits when its parent changes. An earlier reinstall left one holding the microphone for hours.
- Wake word model files are downloaded by `install.sh` and checked against pinned SHA-256 values. They are never committed.

## Known problems

- **The eyes freeze.** The eyes board has no watchdog. After a freeze only a power-off of at least 2 minutes recovers it (20 seconds is not enough). It froze twice on 2026-12-09, once during head motion and once while the robot was asleep and still. We reported it to the eyes' creator: [reachy-eyes#3](https://github.com/brainwavecollective/reachy-eyes/issues/3).
- **The autofocus motor logs I2C errors** (`dw9807`) on every boot. The camera is detected and streams.
- **Volume, wake timing and clock:** see [design lessons](design-lessons.md).
- **Not tested:** boot-to-chat after a cold boot with the cron job alone is checked only by the log; a knock-on-the-head sleep was tried and removed because the robot's own moves set it off.

## Licenses and boundaries

- Not clean-room: the eyes part imports [brainwavecollective/reachy-eyes](https://github.com/brainwavecollective/reachy-eyes). The host's own eyes client is in `host/` and is part of the `host/` code.
- The wake word model, [YannisTevissen/hey-reachy-wakeword](https://huggingface.co/YannisTevissen/hey-reachy-wakeword), is CC BY-NC-SA 4.0: non-commercial use only.
- Decision record: [0004 Ship an interim companion kit](../../decisions/0004-ship-an-interim-companion-kit.md) and [0005 Name the parts and hold the full release](../../decisions/0005-name-the-parts-and-hold-the-full-release.md).
