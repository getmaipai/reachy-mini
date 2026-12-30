---
title: "Rebuild guide"
type: reference
audience: developer
---
# Rebuild guide

How to build a robot like this from bare hardware, in order, and where MaiPai's local brain plugs in. Each step names the page with the detail.

## Build order

**1. The body and the computer** ([Hardware](hardware.md))

- A Raspberry Pi Compute Module 4 with 4 GB. Debian 13. Two Python 3.12 virtual environments, one for the daemon and one for apps.
- Nine Dynamixel XL330 motors on one 1 Mbaud serial bus: ID 10 body yaw, 11 to 16 the head platform, 17 and 18 the antennas. Set position mode, P gain 300 on the head and 200 on the rest, and write each motor's travel limits to its own memory.
- An XMOS XVF3800 USB microphone array with a speaker amplifier. A Pi Camera Module 3 wide. A power button on a Pi pin.

**2. The motor loop** ([Movement](movement-and-vision.md#the-daemon-control-loop))

- A 50 Hz loop: send targets, read positions, solve forward kinematics, step tracking, solve inverse kinematics.
- Stewart platform kinematics with arm 40 mm, rod 85 mm, head offset 177 mm. Body yaw limit 160 degrees, head-to-body yaw limit 65.
- Modes: enabled, disabled, gravity compensation. Copy the present pose into the targets before torque turns on.
- Define the two poses: neutral (identity, antennas plus or minus 0.1745) and sleep (head forward 24 degrees, antennas plus or minus 3.05, motors off).

**3. The daemon and its API** ([System software](system-software.md))

- One long-running service owning hardware. A REST and websocket API on port 8000 for state, targets, wake-up, sleep, volume, apps and media.
- State machine: starting, running, stopping, error. Start asleep, and wake on request.
- Share the camera over a Unix socket (10 fps) and the sound card with `dmix` and `dsnoop`. Support `media/release` and `media/acquire` so another program can borrow them.
- A robot lock so a local app and a remote session cannot fight.

**4. The app system**

- Install an app into the shared environment. Start at most one. Stop with an interrupt, then a kill after 20 seconds. Leave the robot limp at the sleep pose, or return to neutral.
- A startup app launched after the first wake-up. An antenna-touch trigger for wake and start.

**5. Movement polish** ([Movement](movement-and-vision.md))

- One writer at 60 Hz. A queue of moves with a 0.6 s minimum-jerk blend between them.
- Breathing after 0.3 s idle. Listening mode that freezes the antennas and settles the head.
- Recorded emotions (time-stamped head, antenna and yaw frames) and procedural dances at 114 BPM.
- Speech sway from the played audio: 50 ms hops, a voice gate, six sine waves.

**6. Looking at people**

- A face detector on 320-pixel frames, one thread, low priority. Largest face, then nearest. Aim at the nose.
- Undistort the pixel, rotate into world space, point the head, add +15 degrees of pitch, move 15% of the way each 20 ms, give up after 2 s.
- Pause tracking while the robot speaks so the sway does not fight it.

**7. The conversation** ([Conversation](conversation.md))

- Capture 16 kHz audio, keep one channel, send it as it is recorded. Play reply audio the moment it arrives, in 20 ms chunks, with an epoch number so a flush is instant.
- Turn-taking and the reply itself come from the service. On `speech_started`: drop the old response IDs, zero the volume, flush the queue, let the service cancel.
- A local voice detector only for head pose and volume ducking.
- Memory: a small file of short facts, pasted into the prompt at session start.
- Languages: pass a language to the service and add "speak only X" to the prompt. Restart the session on a change.

**8. Personality and tools** ([Personality and tools](personality-and-tools.md))

- A personality is a prompt plus a tool list, a voice and an optional greeting.
- Tools run in the background and return results to the model. The model sees a tool only through its description, so write the description as instructions.
- Start with: emotions, dance, move head, head tracking, camera, sleep, volume, status, time, remember, forget.

**9. Setup and updates**

- Wi-Fi through NetworkManager with a fallback hotspot. Bluetooth Low Energy provisioning with a sealed Wi-Fi password. mDNS so the robot answers at a `.local` name.
- Updates only on request.

## Where the local brain plugs in

The stock app already has a mode for a speech server on your own network.

- Set `HF_REALTIME_CONNECTION_MODE=local` and `HF_REALTIME_WS_URL=ws://<host>:8765/v1/realtime` (`config.py:91-92, 113, 284-286`).
- The robot then skips the Hugging Face allocator and speaks the OpenAI Realtime protocol straight to that address. With no token, it sends a dummy key.
- **The server MaiPai must provide** does the four jobs the cloud service does: voice-activity detection, speech to text, the language model, and text to speech, and it must stream audio back in small pieces.

What the robot's client uses, so a server can implement exactly this:

| Direction | Event | Why |
|---|---|---|
| Robot to server | `session.update` with instructions, voice, `server_vad`, transcription language, tools | Start and change the session |
| Robot to server | `input_audio_buffer.append` (16 kHz mono 16-bit, base64) | The microphone |
| Robot to server | `conversation.item.create` (text, `function_call_output`, `input_image`) | Greeting, tool results, camera pictures |
| Robot to server | `response.create`, `response.cancel` | Ask for a reply, cancel it |
| Server to robot | `input_audio_buffer.speech_started`, `speech_stopped` | Barge-in and the listening pose |
| Server to robot | `conversation.item.input_audio_transcription.delta`, `.completed` | Partial and final text |
| Server to robot | `response.created`, `response.output_audio.delta`, `response.output_audio.done`, `response.done` | The reply audio |
| Server to robot | `response.output_audio_transcript.delta`, `.done` (and `response.output_text.*`) | The reply text, which drives gestures |
| Server to robot | `response.function_call_arguments.done` | Tool calls |
| Server to robot | `error` | Problems |

An optional `speech_to_speech.turn_latency` entry in the `response.done` metadata feeds the latency log.

**This is read from the code and has not been run.** Before relying on it, stand up a small test server and watch the robot connect. Things to confirm: the exact event fields the client checks, whether the settings page accepts a local address, and whether the client behaves with no `model` query (it strips one if given).

**What the server needs to match for the robot to feel the same:**

- Time from the end of your speech to the first reply audio under about a second. The stock service's first audio is a median of 57 ms after the final transcript.
- Server-side voice detection with `interrupt_response` so barge-in works without client code.
- A pause tolerance so the robot does not cut people off. The stock service's settings are unknown, so tune this by listening.
- Voices that suit each personality. The stock app offers nine.

## Making the robot fully local

The stock robot sends audio to the cloud and phones home in other ways. To make it match MaiPai's promise:

1. Replace the speech service with the local server above.
2. Turn telemetry off (`telemetry_enabled=false` in `~/.config/reachy_mini/daemon_config.json`).
3. Do not save a Hugging Face token. The central relay and TURN service start only with one.
4. Stop the `get_time` tool from calling `ipwho.is`: always pass a time zone, or replace the tool.
5. Remove or replace the four web tools in the default personality (search, weather, product facts, docs). They call Hugging Face Spaces.
6. Check the first-run download of the voice detector from GitHub. Cache the file so the robot never needs to fetch it.
7. Put MaiPai Home pairing in front of the daemon's open local API.

The interim kit in `agent/` is the stopgap until these are done. It adds boot-to-chat, auto-sleep, a local wake word and the eyes on top of the stock cloud chat.

## Safety work the stock robot does not do

The stock prompts have one safety sentence and no child protections. MaiPai's safety rules (`docs/SAFETY.md` in the org standards, kept in the `getmaipai/.github` repo) must be applied on the brain side, since the robot trusts whatever the service says.
