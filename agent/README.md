# MaiPai Agent for Reachy Mini

**MaiPai Agent is the part of this project that works today.** It makes a stock Reachy Mini Wireless feel like a companion: it stays asleep and silent at boot, goes to sleep when it is quiet, wakes on "Hey Reachy", and lights the Reachy Eyes. Every feature here was run on a real robot.

Our long-term goal is a robot that runs on 100% local AI. See [the local AI notes](../docs/dev/local-ai/index.md); running without MaiPai Home is **not available yet**. Until it is, the agent is the script we use. When the local brain is ready, the agent goes away.

User guide: [docs/user/agent/index.md](../docs/user/agent/index.md). Developer notes: [docs/dev/agent/index.md](../docs/dev/agent/index.md).

## What it does

- **Boots silent.** After power-on the robot stays asleep until you say "Hey Reachy". Set `AGENT_BOOT_TO_CHAT=1` to wake and chat at boot.
- **Sleeps when no one talks.** After 10 minutes with no one speaking, it stops chat and lowers its head.
- **Wakes on "Hey Reachy".** While asleep it listens for the wake word, then starts chat again. An antenna touch still works too.
- **Drives the Reachy Eyes LED board.** White when idle, cyan when listening, a color per emotion family, party colors during dances, off when asleep. The eyes dim in a dark room. The full map is in [the eye behavior map](../docs/dev/agent/eyes-behavior-map.md).
- **Sets the speaker to 90%** (Pollen's default is 62%; change it with `AGENT_VOLUME`) at boot, and again before and after each wake.
- **Starts silent.** The robot does not speak its usual greeting when it wakes; it waits for you.

It changes one Pollen file, `media_server.py`, for the camera's color and focus, and keeps the original as `media_server.py.maipai-orig`. Switching to Stock puts the original back. Pollen's own wake tone plays as shipped (an earlier kit silenced it; the kit puts the original back, checked against the package record). It reads the daemon's API and journal and calls the same API the dashboard uses.

## Be clear about what this is

- **It is not local AI.** Pollen's conversation app sends your voice to a cloud service. The wake word runs on the robot; the chat does not.
- **It is not clean-room.** The eyes part imports the eyes creator's own library ([brainwavecollective/reachy-eyes](https://github.com/brainwavecollective/reachy-eyes), pinned to one commit). The MaiPai host has its own clean-room eyes client in `host/maipai_body/bodies/reachy_mini/eyes_client.py`; nothing here is copied into `host/`.
- **The wake word model is for non-commercial use only.** "Hey Reachy" comes from [YannisTevissen/hey-reachy-wakeword](https://huggingface.co/YannisTevissen/hey-reachy-wakeword) under CC BY-NC-SA 4.0. The installer downloads it from there and checks its SHA-256; it is not stored in this repo.

## Install

From a computer that can SSH to the robot as `pollen`:

```bash
bash agent/install.sh reachy-mini.local
```

Set `AGENT_SSH_KEY=/path/to/key` if you use a specific key. Run it again any time to update; it keeps your settings. It installs into `~/maipai-agent` on the robot and adds three cron lines (start at boot, restart check every 5 minutes, volume at boot). It also selects the silent-start personality.

## Settings

Edit `~/maipai-agent/agent.env` on the robot. Each setting is explained in [agent.env.example](agent.env.example): boot to chat, minutes before sleep (0 turns it off), wake word on or off, wake word threshold, and speaker volume. The service sets the volume when it starts and again after each wake, because the chat app can start at Pollen's default (62%). The boot job covers a fresh boot.

## Silent start and volume

- The chat app speaks a greeting when it starts. `silent-start.sh` (run by `install.sh`) copies Pollen's default personality into a personality of our own, `silent_start`, whose greeting asks the model to stay quiet, and selects it for startup. Pollen's files are not changed. Set `AGENT_SILENT_START=0` and run `silent-start.sh` to go back. We checked the app log: the model answers the prompt with its idle tool and says nothing.
- The service sets the speaker volume before it starts the chat app, so the first sound is at your level. It sets it again 20 seconds after each wake.
- The wake word listener logs near misses (scores from 0.2 up to the threshold) to `wake.log`, so the threshold can be tuned from real attempts.

## How it works

- `agent_service.py` polls the daemon once a second. The head pose says asleep or awake. The journal says which emotion, dance or speech is happening.
- While asleep it asks the daemon to release the microphone (`POST /api/media/release`, Pollen's direct-access mode) and runs `wake_listener.py`. Before the robot wakes, it stops the listener and gives the microphone back (`/api/media/acquire`). An antenna touch also makes it give the microphone back.
- `expression_model.py` answers one question, whether the face in view is smiling, so the robot can smile back. The model is [EmotiEffLib](https://github.com/sb-ai-lab/EmotiEffLib) `enet_b0_8_best_vgaf` (Apache-2.0), downloaded by `install.sh` with a pinned checksum.
- `wake_listener.py` reads 16 kHz audio with `arecord` and runs the openWakeWord feature models plus the "Hey Reachy" head with onnxruntime. Reading the sound card directly uses far less CPU than Pollen's WebRTC stream, which always carries video (about 1.5 cores to decode).
- Waking calls `/api/apps/start-app/<startup app>`; the chat app plays Pollen's own wake-up move from the sleep pose. Sleeping calls `stop-current-app`, then `goto_sleep`.

Logs on the robot: `~/maipai-agent/agent.log` and `~/maipai-agent/wake.log`.

## Known problem: the eyes freeze

The eye board's firmware sometimes stops answering. It happened during head motion and once while the robot was asleep and still. The kit notices (no answer for 15 seconds) and stops sending, but it cannot recover the board. Only power does: **turn the robot off for at least 2 minutes**, then on. 20 seconds is not enough. We have reported this to the eyes' creator.

## Remove it

On the robot: remove the `maipai-agent` lines with `crontab -e`, run `pkill -f maipai-agent/agent_service.py`, then delete `~/maipai-agent`.
